"""
- Title:    Data platform admin API
- Author:   Angel Martinez-Tenor

Admin-only control surface for the platform's data layer and AI Gateway
governance — every route below (except /healthz) requires the shared
ADMIN_API_KEY bearer token, never a Keycloak end-user token, per this service's
"admin tenant only" scope (see settings.yaml's header comment). It is not routed
through Traefik's public entrypoint by anything other than ui-react's admin-only
Settings page, which already gates its own "Data Platform" section on
`identity.orgId === ADMIN_ORG_ID` before ever calling here.

Pipeline job status/control (GET/POST /pipeline/jobs*) only works when this
process is itself running inside a real k3s cluster — see
core.k8s_jobs.in_cluster_config_available — since a docker-compose deployment
has no Kubernetes API to call — and so do the Platform page's Start/Stop buttons
(POST /platform/components/{name}/start|stop) and the Health tab's CPU/memory figures
(GET /platform/resources). /roadmap, /gateway/rate-limits, /platform/status (the admin
dashboard's health feed — probes only, without pod details, outside k8s) and
POST /platform/components/{name}/ping work in both.
"""

from __future__ import annotations

import dataclasses
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path

import redis
from ai_circus_shared.auth import ADMIN_ORG_ID, is_admin_bearer_token
from ai_circus_shared.cache import TenantCache
from ai_circus_shared.cdc import ensure_slot, poll_changes, slot_status
from ai_circus_shared.document_store import DbSession, DocumentStore
from ai_circus_shared.document_store import get_session as get_document_session
from ai_circus_shared.events import EventConsumer, EventProducer, connect_consumer
from ai_circus_shared.governance_events import AiSystemStatusData
from ai_circus_shared.scenario_schema import ScenarioDefinition, resolve_scenarios
from confluent_kafka import Producer
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from kubernetes.client.exceptions import ApiException
from pydantic import BaseModel, ValidationError

from data_platform_manager import get_env_config
from data_platform_manager.core import (
    gateway,
    governance_audit,
    k8s_jobs,
    lakehouse,
    platform_status,
    policy_admin,
    resources,
    semantic,
    workloads,
)
from data_platform_manager.core.cache_client import get_client
from data_platform_manager.core.events_client import get_producer
from data_platform_manager.core.roadmap import Capability, get_roadmap

router = APIRouter()
logger = logging.getLogger(__name__)

_JOB_STATUS_CACHE_TTL_SECONDS = 5
_TRIGGER_HISTORY_COLLECTION = "pipeline-triggers"
_TRIGGER_EVENTS_TOPIC = "pipeline-triggers"
_EVENT_POLL_TIMEOUT_SECONDS = 1.0
# Empirically, a brand-new consumer group's first ~3 poll() calls return None
# while it joins the group — 6 gives comfortable margin over that before
# concluding the topic is genuinely empty (worst case ~6s, a manual admin
# "Refresh" click, not a hot path).
_EVENT_POLL_ATTEMPTS = 6
_EVENT_POLL_MAX_MESSAGES = 50
# The `documents` table (ai_circus_shared.document_store) is the CDC demo
# source — it's already populated by real usage (the pipeline-trigger audit
# trail above), so a change genuinely shows up here without needing a
# separate table just for this.
_CDC_SLOT_NAME = "data_platform_manager_documents"
_CDC_EVENTS_TOPIC = "cdc.documents"
# The lakehouse's demo table snapshots the SAME collection CDC watches — one
# periodic full-table snapshot (lakehouse) alongside one per-row change feed
# (CDC), over the same underlying data, showing why a platform wants both.
_LAKEHOUSE_TABLE_NAME = "pipeline_triggers"


def require_admin(authorization: str | None = Header(default=None)) -> None:
    """Gate every route in this router but /healthz on the shared admin bearer
    token — same check platform-registry's own require_admin performs.
    """
    config = get_env_config()
    if not is_admin_bearer_token(authorization, config.ADMIN_API_KEY.get_secret_value()):
        raise HTTPException(status_code=401, detail="Admin bearer token required.")


def get_cache(client: redis.Redis = Depends(get_client)) -> TenantCache:
    """FastAPI dependency: a TenantCache bound to this process's Valkey connection."""
    return TenantCache(_client=client)


def get_event_producer(producer: Producer = Depends(get_producer)) -> EventProducer:
    """FastAPI dependency: an EventProducer bound to this process's Kafka connection."""
    return EventProducer(_client=producer)


class JobStatusOut(BaseModel):
    """One pipeline job's current state."""

    name: str
    state: str
    started_at: str | None
    completed_at: str | None


class PipelineJobsOut(BaseModel):
    """GET /pipeline/jobs response — either real statuses, or why they're unavailable."""

    available: bool
    reason: str | None = None
    jobs: list[JobStatusOut] = []


class RateLimitOut(BaseModel):
    """One routed model's static rpm/tpm ceiling."""

    model_name: str | None
    rpm: int | None
    tpm: int | None


class BudgetOut(BaseModel):
    """One org's configured monthly AI Gateway spend cap plus its current spend."""

    org_id: str
    monthly_cap_usd: float
    spend_usd: float


class BudgetSetIn(BaseModel):
    """Body for PUT /gateway/budgets/{org_id}."""

    monthly_cap_usd: float


# Collection this service's own document store keeps every configured budget
# cap under (see ai_circus_shared.document_store) — owned by ADMIN_ORG_ID with
# one doc per target org, not each org's own collection, so /gateway/budgets can
# list every configured org in a single query.
_BUDGETS_COLLECTION = "ai-gateway-budgets"
# Must match llm_gateway.budget_hook's _CAP_KEY/_spend_key exactly — that hook
# can't import ai_circus_shared.cache itself (fastapi version conflict with
# litellm[proxy], see its module docstring) and hand-matches this key format.
_BUDGET_CAP_KEY = "llm_budget_cap"
_BUDGET_SPEND_KEY_PREFIX = "llm_budget_spend"


def _budget_spend_key() -> str:
    return f"{_BUDGET_SPEND_KEY_PREFIX}:{datetime.now(UTC):%Y-%m}"


@router.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness check — no auth, matches every other service's convention."""
    return {"status": "ok"}


@router.get("/platform/status", dependencies=[Depends(require_admin)])
async def platform_status_endpoint() -> dict[str, object]:
    """Admin dashboard feed: every microservice/infra/observability component's health
    (concurrent in-cluster probes, plus pod ready/restart counts when running on k8s)
    and the admin console URL of each — see core.platform_status for the target list.
    """
    return (await platform_status.collect()).as_dict()


@router.get("/platform/resources", dependencies=[Depends(require_admin)])
def platform_resources() -> dict[str, object]:
    """Admin usage feed (Health tab): node CPU/memory against allocatable, per-workload usage against
    its memory limit (Kubernetes Metrics API, k3s only) and GPU telemetry (NVML) — see
    core.resources. Unavailable parts come back as `available: false` + a reason, not errors.
    """
    return resources.collect().as_dict()


class PingOut(BaseModel):
    """POST /platform/components/{name}/ping — one row per probe, in order."""

    name: str
    results: list[dict[str, object]]


@router.post("/platform/components/{name}/ping", response_model=PingOut, dependencies=[Depends(require_admin)])
async def ping_component(name: str) -> PingOut:
    """Probe one dashboard component a few times in a row, on demand."""
    target = platform_status.get_target(name)
    if target is None:
        raise HTTPException(status_code=404, detail=f"Unknown platform component {name!r}.")
    results = await platform_status.ping(target)
    return PingOut(name=name, results=[dataclasses.asdict(r) for r in results])


class ServiceActionOut(BaseModel):
    """POST /platform/components/{name}/start|stop — what was asked; the Health poll shows progress."""

    name: str
    action: str
    requested_at: str


def _set_service_running(name: str, running: bool) -> ServiceActionOut:
    if not k8s_jobs.in_cluster_config_available():
        raise HTTPException(
            status_code=501,
            detail="Start/stop needs the k3s deployment; under docker-compose use `docker compose start|stop`.",
        )
    if name not in workloads.OPTIONAL_SERVICES:
        raise HTTPException(status_code=404, detail=f"{name!r} is not an optional service that can be started/stopped.")
    try:
        workloads.set_running(name, running)
    except workloads.NotDeployedError as exc:
        hint = workloads.OPTIONAL_SERVICES[name].deploy_hint
        raise HTTPException(status_code=409, detail=f"{name!r} is not deployed — deploy it with `{hint}`.") from exc
    except ApiException as exc:
        raise HTTPException(status_code=502, detail=f"Kubernetes API error: {exc.reason}") from exc
    action = "start" if running else "stop"
    logger.info("Admin %s of optional service %r", action, name)
    return ServiceActionOut(name=name, action=action, requested_at=datetime.now(UTC).isoformat())


@router.post(
    "/platform/components/{name}/start",
    status_code=202,
    response_model=ServiceActionOut,
    dependencies=[Depends(require_admin)],
)
def start_component(name: str) -> ServiceActionOut:
    """Scale an optional service (core.workloads.OPTIONAL_SERVICES) back to 1 replica."""
    return _set_service_running(name, running=True)


@router.post(
    "/platform/components/{name}/stop",
    status_code=202,
    response_model=ServiceActionOut,
    dependencies=[Depends(require_admin)],
)
def stop_component(name: str) -> ServiceActionOut:
    """Scale an optional service to 0 replicas — its data (PVCs) and config stay."""
    return _set_service_running(name, running=False)


@router.get("/roadmap", response_model=list[Capability], dependencies=[Depends(require_admin)])
def roadmap() -> list[Capability]:
    """The data platform's capability status matrix (live/partial/planned)."""
    return get_roadmap()


@router.get("/gateway/rate-limits", response_model=list[RateLimitOut], dependencies=[Depends(require_admin)])
def gateway_rate_limits() -> list[dict[str, object]]:
    """Read-only report of llm-gateway's static per-model rpm/tpm ceilings."""
    config = get_env_config()
    try:
        return gateway.get_rate_limits(config.LLM_GATEWAY_URL, config.LLM_GATEWAY_API_KEY.get_secret_value())
    except gateway.LlmGatewayError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/gateway/budgets", response_model=list[BudgetOut], dependencies=[Depends(require_admin)])
def list_gateway_budgets(
    cache: TenantCache = Depends(get_cache),
    session: DbSession = Depends(get_document_session),
) -> list[BudgetOut]:
    """Every org with a configured monthly AI Gateway spend cap, plus its current
    month's spend — read straight from the same Valkey counter llm-gateway's
    budget_hook increments after every real completion. An org with no cap set
    here is unlimited and never appears in this list (budgets are opt-in).
    """
    store = DocumentStore(session)
    return [
        BudgetOut(
            org_id=doc.doc_id,
            monthly_cap_usd=doc.content["monthly_cap_usd"],
            spend_usd=float(cache.get(doc.doc_id, _budget_spend_key()) or 0.0),
        )
        for doc in store.list(ADMIN_ORG_ID, _BUDGETS_COLLECTION)
    ]


@router.put("/gateway/budgets/{org_id}", response_model=BudgetOut, dependencies=[Depends(require_admin)])
def set_gateway_budget(
    org_id: str,
    body: BudgetSetIn,
    cache: TenantCache = Depends(get_cache),
    session: DbSession = Depends(get_document_session),
    authorization: str | None = Header(default=None),
) -> BudgetOut:
    """Set (or update) one org's monthly AI Gateway spend cap.

    Durable in this service's own document store (survives a Valkey flush/
    restart) and mirrored into Valkey so llm-gateway's budget_hook can enforce
    it on its hot path with zero calls back to this service.
    """
    store = DocumentStore(session)
    previous = store.get(ADMIN_ORG_ID, _BUDGETS_COLLECTION, org_id)
    # Snapshot before put(): `previous` is the live row and put() updates it in place.
    before = {"monthly_cap_usd": previous.content["monthly_cap_usd"]} if previous is not None else None
    store.put(ADMIN_ORG_ID, _BUDGETS_COLLECTION, org_id, {"monthly_cap_usd": body.monthly_cap_usd})
    cache.set(org_id, _BUDGET_CAP_KEY, str(body.monthly_cap_usd))
    governance_audit.record_budget_change(
        authorization=authorization,
        action="gateway.budget.set",
        org_id=org_id,
        before=before,
        after={"monthly_cap_usd": body.monthly_cap_usd},
    )
    return BudgetOut(
        org_id=org_id,
        monthly_cap_usd=body.monthly_cap_usd,
        spend_usd=float(cache.get(org_id, _budget_spend_key()) or 0.0),
    )


@router.delete("/gateway/budgets/{org_id}", dependencies=[Depends(require_admin)])
def delete_gateway_budget(
    org_id: str,
    cache: TenantCache = Depends(get_cache),
    session: DbSession = Depends(get_document_session),
    authorization: str | None = Header(default=None),
) -> dict[str, bool]:
    """Remove an org's cap — makes it unlimited again, not "zero budget"."""
    store = DocumentStore(session)
    previous = store.get(ADMIN_ORG_ID, _BUDGETS_COLLECTION, org_id)
    before = {"monthly_cap_usd": previous.content["monthly_cap_usd"]} if previous is not None else None
    deleted = store.delete(ADMIN_ORG_ID, _BUDGETS_COLLECTION, org_id)
    cache.delete(org_id, _BUDGET_CAP_KEY)
    if deleted:
        governance_audit.record_budget_change(
            authorization=authorization,
            action="gateway.budget.deleted",
            org_id=org_id,
            before=before,
            after=None,
        )
    return {"deleted": deleted}


async def _read_bounded_body(request: Request, limit: int) -> bytes:
    """The raw request body, refusing anything over `limit` bytes without buffering it all."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise HTTPException(status_code=413, detail="Request body too large.")
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > limit:
            raise HTTPException(status_code=413, detail="Request body too large.")
    return bytes(body)


@router.post("/governance/policy/invalidate")
async def invalidate_policy(
    request: Request,
    cache: TenantCache = Depends(get_cache),
    x_governance_timestamp: str | None = Header(default=None),
    x_governance_signature: str | None = Header(default=None),
) -> dict[str, bool]:
    """Tell llm-gateway to forget (or replace) its cached policy decision for one tenant's AI system.

    Called by an external governance tool, so it is authenticated by an HMAC signature over
    `"<X-Governance-Timestamp>.<raw body>"` (secret: GOVERNANCE_POLICY_HMAC_SECRET) instead of
    the admin bearer token, and answers 404 until that secret is configured. See
    core/policy_admin.py and docs/governance/policy.md.
    """
    config = get_env_config()
    secret = config.GOVERNANCE_POLICY_HMAC_SECRET.get_secret_value() if config.GOVERNANCE_POLICY_HMAC_SECRET else None
    if not secret:
        raise HTTPException(
            status_code=404, detail="Policy invalidation is not enabled (GOVERNANCE_POLICY_HMAC_SECRET)."
        )
    body = await _read_bounded_body(request, policy_admin.MAX_BODY_BYTES)
    if not policy_admin.signature_is_valid(
        secret, timestamp=x_governance_timestamp, signature=x_governance_signature, body=body
    ):
        raise HTTPException(status_code=401, detail="Invalid or stale signature.")
    try:
        parsed = policy_admin.PolicyInvalidateIn.model_validate_json(body)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors(include_url=False, include_input=False)) from exc

    ttl = int(config.GOVERNANCE_POLICY_PUSH_TTL_SECONDS or policy_admin.DEFAULT_PUSH_TTL_SECONDS)
    overwritten = await run_in_threadpool(policy_admin.apply_invalidation, cache, parsed, default_ttl=ttl)
    await run_in_threadpool(
        governance_audit.record_change,
        authorization=f"Bearer {config.ADMIN_API_KEY.get_secret_value()}",
        action="policy.overwritten" if overwritten else "policy.invalidated",
        target_type="policy",
        target_id=f"{parsed.tenant_id}/{parsed.ai_system_id}",
        org_id=parsed.tenant_id,
        before=None,
        after=policy_admin.audit_summary(parsed),
    )
    if overwritten and parsed.decision is not None:
        policy_admin.get_events().emit(
            "ai_system.status_applied",
            AiSystemStatusData(
                ai_system_id=parsed.ai_system_id,
                tenant_id=parsed.tenant_id,
                status=parsed.decision.obligations.status,
                policy_version=parsed.decision.policy_version,
            ),
            tenant_id=parsed.tenant_id,
            ai_system_id=parsed.ai_system_id,
        )
    return {"invalidated": True, "overwritten": overwritten}


@router.get("/pipeline/jobs", response_model=PipelineJobsOut, dependencies=[Depends(require_admin)])
def pipeline_jobs(cache: TenantCache = Depends(get_cache)) -> PipelineJobsOut:
    """Status of etl-tabular/training/etl-vectorize. Only meaningful in k3s — a
    docker-compose deployment has no Jobs API to query (run `make pipeline`
    directly there instead). Each job's status is cached briefly so a UI polling
    this endpoint doesn't hammer the Kubernetes API on every render.
    """
    if not k8s_jobs.in_cluster_config_available():
        return PipelineJobsOut(
            available=False,
            reason="Job status/control requires the k3s deployment. In docker-compose, run `make pipeline` directly.",
        )
    statuses: list[JobStatusOut] = []
    for name in k8s_jobs.PIPELINE_JOBS:
        cache_key = f"job-status:{name}"
        cached = cache.get(ADMIN_ORG_ID, cache_key)
        if cached is not None:
            state, started_at, completed_at = cached.split("|")
            statuses.append(
                JobStatusOut(name=name, state=state, started_at=started_at or None, completed_at=completed_at or None)
            )
            continue
        status = k8s_jobs.get_job_status(name)
        cache.set(
            ADMIN_ORG_ID,
            cache_key,
            f"{status.state}|{status.started_at or ''}|{status.completed_at or ''}",
            ttl_seconds=_JOB_STATUS_CACHE_TTL_SECONDS,
        )
        statuses.append(
            JobStatusOut(name=name, state=status.state, started_at=status.started_at, completed_at=status.completed_at)
        )
    return PipelineJobsOut(available=True, jobs=statuses)


@router.post("/pipeline/jobs/{name}/trigger", status_code=202, dependencies=[Depends(require_admin)])
def trigger_pipeline_job(
    name: str,
    cache: TenantCache = Depends(get_cache),
    session: DbSession = Depends(get_document_session),
    events: EventProducer = Depends(get_event_producer),
) -> dict[str, str]:
    """Delete-and-recreate one pipeline Job (etl-tabular/training/etl-vectorize).
    Every trigger is recorded to this service's own document store (the durable
    audit trail — visible to an operator even after the Job itself is long gone)
    and immediately invalidates that job's cached status. It's also published to
    the optional Data Platform profile's Kafka topic, best-effort: if that
    profile isn't running, the publish silently does nothing (see
    ai_circus_shared.events' module docstring) — it must never turn a real,
    successful trigger into a failed HTTP response.
    """
    if not k8s_jobs.in_cluster_config_available():
        raise HTTPException(
            status_code=501,
            detail="Job control requires the k3s deployment. In docker-compose, run `make pipeline` directly.",
        )
    if name not in k8s_jobs.PIPELINE_JOBS:
        raise HTTPException(status_code=404, detail=f"Unknown pipeline job {name!r}.")
    try:
        k8s_jobs.trigger_job(name)
    except ApiException as exc:
        raise HTTPException(status_code=502, detail=f"Kubernetes API error: {exc.reason}") from exc

    cache.delete(ADMIN_ORG_ID, f"job-status:{name}")
    store = DocumentStore(session)
    triggered_at = datetime.now(UTC).isoformat()
    event = {"job": name, "triggered_at": triggered_at}
    store.put(ADMIN_ORG_ID, _TRIGGER_HISTORY_COLLECTION, str(uuid.uuid4()), event)

    try:
        events.publish(ADMIN_ORG_ID, _TRIGGER_EVENTS_TOPIC, event)
    except Exception:
        # Best-effort by design (see docstring above) — the trigger itself
        # already succeeded and is durably recorded in the document store.
        logger.warning("Failed to publish pipeline-trigger event for job %r", name, exc_info=True)

    return event


class GpuNodeOut(BaseModel):
    """One cluster node's allocatable NVIDIA GPU count."""

    name: str
    gpus: int


class DlJobOut(BaseModel):
    """One deep_learning scenario's in-cluster training Job."""

    scenario_slug: str
    title: str
    modality: str
    job_name: str
    state: str
    started_at: str | None
    completed_at: str | None


class DlStatusOut(BaseModel):
    """GET /deep-learning/status — cluster GPU capacity + per-scenario training Jobs."""

    available: bool
    reason: str | None = None
    cluster_gpus: int = 0
    gpu_nodes: list[GpuNodeOut] = []
    jobs: list[DlJobOut] = []


def _dl_scenarios() -> dict[str, ScenarioDefinition]:
    return resolve_scenarios(Path(get_env_config().SCENARIOS_DIR), "", kind="deep_learning")


@router.get("/deep-learning/status", response_model=DlStatusOut, dependencies=[Depends(require_admin)])
def deep_learning_status() -> DlStatusOut:
    """Whether the cluster exposes any GPU, and each deep_learning scenario's training
    Job state. The deployed *model* (trained where, how accurate) is dl-inference's
    GET /models/{slug} — this endpoint only knows about Kubernetes.
    """
    if not k8s_jobs.in_cluster_config_available():
        return DlStatusOut(
            available=False,
            reason="In-cluster training requires the k3s deployment. Train on a host with `make dl-train` instead.",
        )
    try:
        nodes = k8s_jobs.cluster_gpus()
        jobs = []
        for slug, definition in _dl_scenarios().items():
            assert definition.deep_learning is not None
            status = k8s_jobs.get_job_status(k8s_jobs.dl_job_name(slug))
            jobs.append(
                DlJobOut(
                    scenario_slug=slug,
                    title=definition.title,
                    modality=definition.deep_learning.modality,
                    job_name=status.name,
                    state=status.state,
                    started_at=status.started_at,
                    completed_at=status.completed_at,
                )
            )
    except ApiException as exc:
        raise HTTPException(status_code=502, detail=f"Kubernetes API error: {exc.reason}") from exc
    return DlStatusOut(
        available=True,
        cluster_gpus=sum(n.gpus for n in nodes),
        gpu_nodes=[GpuNodeOut(name=n.name, gpus=n.gpus) for n in nodes],
        jobs=jobs,
    )


@router.post("/deep-learning/{scenario_slug}/train", status_code=202, dependencies=[Depends(require_admin)])
def train_deep_learning_scenario(
    scenario_slug: str,
    session: DbSession = Depends(get_document_session),
    events: EventProducer = Depends(get_event_producer),
) -> dict[str, object]:
    """Start (or restart) one deep_learning scenario's training Job. Requests a GPU only
    when a node advertises one; otherwise the Job trains with the scenario's reduced CPU
    budget. Audited + published exactly like the tabular pipeline triggers above.
    """
    if not k8s_jobs.in_cluster_config_available():
        raise HTTPException(
            status_code=501,
            detail="In-cluster training requires the k3s deployment. Train on a host with `make dl-train` instead.",
        )
    if scenario_slug not in _dl_scenarios():
        raise HTTPException(status_code=404, detail=f"Unknown deep_learning scenario {scenario_slug!r}.")
    try:
        gpu = k8s_jobs.trigger_dl_training(scenario_slug)
    except ApiException as exc:
        raise HTTPException(status_code=502, detail=f"Kubernetes API error: {exc.reason}") from exc

    event: dict[str, object] = {
        "job": k8s_jobs.dl_job_name(scenario_slug),
        "scenario_slug": scenario_slug,
        "gpu": gpu,
        "triggered_at": datetime.now(UTC).isoformat(),
    }
    DocumentStore(session).put(ADMIN_ORG_ID, _TRIGGER_HISTORY_COLLECTION, str(uuid.uuid4()), event)
    try:
        events.publish(ADMIN_ORG_ID, _TRIGGER_EVENTS_TOPIC, event)
    except Exception:
        logger.warning("Failed to publish deep-learning trigger event for %r", scenario_slug, exc_info=True)
    return event


@router.get("/pipeline/triggers/history", dependencies=[Depends(require_admin)])
def trigger_history(session: DbSession = Depends(get_document_session)) -> list[dict[str, object]]:
    """Most-recently-triggered-first audit trail of every job this service has run —
    the durable record (Postgres), unlike GET /events/pipeline-triggers below.
    """
    store = DocumentStore(session)
    return [doc.content for doc in store.list(ADMIN_ORG_ID, _TRIGGER_HISTORY_COLLECTION)]


@router.get("/events/pipeline-triggers", dependencies=[Depends(require_admin)])
def recent_pipeline_trigger_events() -> list[dict[str, object]]:
    """Recent pipeline-trigger events read directly off the Kafka topic — proof
    the optional Data Platform profile's event stream is actually working, not
    the durable source of truth (see /pipeline/triggers/history for that).
    Returns an empty list, not an error, if that profile isn't running: this
    uses a fresh, uniquely-named consumer group per call (auto.offset.reset=
    earliest) specifically so every call re-reads from the beginning of the
    topic rather than draining it across calls — the right trade-off for a
    low-volume admin visibility endpoint, not a real streaming consumer.

    Deliberately polls a *fixed* number of times rather than stopping at the
    first empty one: confirmed live against a real broker that a brand-new
    consumer group's first few poll() calls return None while it joins the
    group / gets its partition assignment, even when messages already exist —
    stopping early would almost always (wrongly) report "no events".
    """
    config = get_env_config()
    consumer = EventConsumer(_client=connect_consumer(config, group_id=f"data-platform-manager-viewer-{uuid.uuid4()}"))
    consumer.subscribe(ADMIN_ORG_ID, _TRIGGER_EVENTS_TOPIC)
    events: list[dict[str, object]] = []
    try:
        for _ in range(_EVENT_POLL_ATTEMPTS):
            if len(events) >= _EVENT_POLL_MAX_MESSAGES:
                break
            event = consumer.poll(timeout_seconds=_EVENT_POLL_TIMEOUT_SECONDS)
            if event is not None:
                events.append(event)
    except Exception:
        logger.warning("Failed to read pipeline-trigger events from Kafka", exc_info=True)
        return []
    finally:
        consumer.close()
    return events


class CdcStatusOut(BaseModel):
    """Whether the CDC replication slot exists yet, and its current position."""

    slot_exists: bool
    active: bool | None = None
    confirmed_flush_lsn: str | None = None


@router.get("/cdc/status", response_model=CdcStatusOut, dependencies=[Depends(require_admin)])
def cdc_status(session: DbSession = Depends(get_document_session)) -> CdcStatusOut:
    """Whether the `documents` table's logical replication slot has been
    created yet (see POST /cdc/poll) and its current WAL position — proof the
    slot is real and advancing, not just "created once and forgotten".
    """
    status = slot_status(session, _CDC_SLOT_NAME)
    if status is None:
        return CdcStatusOut(slot_exists=False)
    return CdcStatusOut(slot_exists=True, active=status["active"], confirmed_flush_lsn=status["confirmed_flush_lsn"])


@router.post("/cdc/poll", dependencies=[Depends(require_admin)])
def cdc_poll(
    session: DbSession = Depends(get_document_session),
    events: EventProducer = Depends(get_event_producer),
) -> dict[str, object]:
    """Change-data-capture, on demand: create the `documents` table's logical
    replication slot if it doesn't exist yet, fetch every row-level change
    since the last poll (a real Postgres WAL read — see
    ai_circus_shared.cdc's module docstring — not the application re-publishing
    its own writes, unlike POST /pipeline/jobs/{name}/trigger's best-effort
    publish above), and forward each one to Kafka as its own event.

    On-demand rather than a background loop: this is a reference/demo
    framework, not a production CDC pipeline — an admin clicking "poll now"
    (or a cron hitting this endpoint) is a proportionate way to prove the
    change feed is real without adding a long-running task's lifecycle
    (start/stop/crash-recovery) to this service.
    """
    just_created = ensure_slot(session, _CDC_SLOT_NAME)
    changes = poll_changes(session, _CDC_SLOT_NAME)
    for change in changes:
        try:
            events.publish(ADMIN_ORG_ID, _CDC_EVENTS_TOPIC, change.to_dict())
        except Exception:
            logger.warning("Failed to publish CDC event for %s.%s", change.schema, change.table, exc_info=True)
    return {"slot_created": just_created, "changes_captured": len(changes), "changes": [c.to_dict() for c in changes]}


@router.post("/lakehouse/ingest", dependencies=[Depends(require_admin)])
def lakehouse_ingest(session: DbSession = Depends(get_document_session)) -> dict[str, object]:
    """Snapshot the pipeline-trigger audit trail's current rows into a
    versioned Iceberg table (see core/lakehouse.py) — a real Parquet write to
    the same SeaweedFS every other service already uses, cataloged in this
    service's own Postgres database. Every call adds a new snapshot; nothing
    is overwritten, so the table's row/snapshot counts both grow each time
    (unlike the CDC endpoints above, which only forward what *changed*).
    """
    config = get_env_config()
    catalog = lakehouse.get_catalog(config)
    store = DocumentStore(session)
    return lakehouse.ingest(catalog, store, ADMIN_ORG_ID, _TRIGGER_HISTORY_COLLECTION, _LAKEHOUSE_TABLE_NAME)


@router.get("/lakehouse/tables", dependencies=[Depends(require_admin)])
def lakehouse_tables() -> list[str]:
    """Every Iceberg table under the lakehouse namespace — [] before the first ingest."""
    config = get_env_config()
    return lakehouse.list_tables(lakehouse.get_catalog(config))


@router.get("/lakehouse/tables/{table_name}", dependencies=[Depends(require_admin)])
def lakehouse_table(table_name: str) -> dict[str, object]:
    """Row/snapshot counts for one Iceberg table."""
    config = get_env_config()
    info = lakehouse.table_info(lakehouse.get_catalog(config), table_name)
    if info is None:
        raise HTTPException(status_code=404, detail=f"Unknown lakehouse table {table_name!r}.")
    return info


class SemanticViewOut(BaseModel):
    """One entry of the semantic model — the named query itself, not its result."""

    name: str
    description: str
    sql: str


@router.get("/semantic/views", response_model=list[SemanticViewOut], dependencies=[Depends(require_admin)])
def semantic_views() -> list[semantic.SemanticView]:
    """The semantic model: every named, federated query this service can run —
    see core/semantic.py's module docstring for what "federated" means here.
    """
    return semantic.SEMANTIC_VIEWS


@router.post("/semantic/views/{name}/query", dependencies=[Depends(require_admin)])
def semantic_query(name: str) -> dict[str, object]:
    """Run one semantic view: federates the lakehouse's Iceberg table with
    platform-registry's real entitlements/scenarios tables through an embedded
    DuckDB engine (see core/semantic.py) and returns the result rows.
    """
    view = semantic.get_view(name)
    if view is None:
        raise HTTPException(status_code=404, detail=f"Unknown semantic view {name!r}.")
    config = get_env_config()
    return semantic.run_query(view, config, _LAKEHOUSE_TABLE_NAME)
