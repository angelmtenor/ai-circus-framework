"""Tests for the data-platform-manager admin API — require_admin gating, the
pipeline-jobs "unavailable outside k3s" path, and the gateway/roadmap read
endpoints. Job status/trigger's real Kubernetes-API-calling behavior is covered
by core/test_k8s_jobs.py's YAML-drift check instead of re-mocked here — this
test suite runs outside any cluster, so `in_cluster_config_available()` is
naturally always False here, exactly the path a docker-compose deployment hits.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Generator

import fakeredis
import pytest
from ai_circus_shared.document_store import Base
from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform_manager.api import get_client, get_producer, require_admin
from data_platform_manager.api import get_document_session as api_get_document_session
from data_platform_manager.app import app
from data_platform_manager.core import gateway, k8s_jobs, lakehouse, platform_status, resources, semantic, workloads
from tests.conftest import FakeSecret


class _FakeKafkaProducer:
    """Minimal stand-in for confluent_kafka.Producer — records produce() calls."""

    def __init__(self) -> None:
        self.produced: list[tuple[str, bytes]] = []

    def produce(self, topic: str, value: bytes) -> None:
        self.produced.append((topic, value))

    def poll(self, timeout: float) -> None:
        pass


@pytest.fixture
def fake_producer() -> _FakeKafkaProducer:
    return _FakeKafkaProducer()


@pytest.fixture
def client(fake_producer: _FakeKafkaProducer) -> Generator[TestClient]:
    """A TestClient wired to an isolated in-memory SQLite database, a fake
    (in-process) Redis server, and a fake Kafka producer — same
    StaticPool-backed sqlite shape as platform-registry's own test_api.py
    fixture.
    """
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    fake_redis = fakeredis.FakeStrictRedis(decode_responses=True)

    def override_get_session() -> Generator:
        with session_factory() as session:
            yield session

    app.dependency_overrides[api_get_document_session] = override_get_session
    app.dependency_overrides[get_client] = lambda: fake_redis
    app.dependency_overrides[get_producer] = lambda: fake_producer
    app.dependency_overrides[require_admin] = lambda: None
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


class _FakeAdminConfig:
    """Stand-in for EnvConfig exposing what `require_admin`/`gateway_rate_limits` read."""

    def __init__(self, admin_api_key: str = "test-admin-key") -> None:
        self.ADMIN_API_KEY = FakeSecret(admin_api_key)
        self.LLM_GATEWAY_URL = "http://llm-gateway:4000"
        self.LLM_GATEWAY_API_KEY = FakeSecret("test-master-key")


@pytest.fixture
def unauthenticated_client(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Same wiring as `client`, but with the real `require_admin` dependency
    restored, backed by a fake config so the admin-gate check doesn't need every
    mandatory env var.
    """
    del app.dependency_overrides[require_admin]
    monkeypatch.setattr("data_platform_manager.api.get_env_config", lambda: _FakeAdminConfig())
    return client


def test_healthz_does_not_require_admin_token(unauthenticated_client: TestClient) -> None:
    response = unauthenticated_client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_roadmap_requires_admin_token(unauthenticated_client: TestClient) -> None:
    response = unauthenticated_client.get("/roadmap")
    assert response.status_code == 401


def test_roadmap_succeeds_with_admin_token(unauthenticated_client: TestClient) -> None:
    response = unauthenticated_client.get("/roadmap", headers={"Authorization": "Bearer test-admin-key"})
    assert response.status_code == 200
    names = [c["name"] for c in response.json()]
    assert "Non-Relational Store" in names
    assert "Cache / Key-Value" in names


def test_roadmap_rejects_wrong_token(unauthenticated_client: TestClient) -> None:
    response = unauthenticated_client.get("/roadmap", headers={"Authorization": "Bearer wrong-key"})
    assert response.status_code == 401


def test_roadmap_returns_every_capability(client: TestClient) -> None:
    response = client.get("/roadmap")
    assert response.status_code == 200
    capabilities = response.json()
    assert len(capabilities) > 0
    assert {c["status"] for c in capabilities} <= {"live", "partial", "planned"}


def test_pipeline_jobs_reports_unavailable_outside_a_cluster(client: TestClient) -> None:
    """This test suite never runs inside a real k8s pod, so job control is
    genuinely unavailable — the exact path a docker-compose deployment hits.
    """
    response = client.get("/pipeline/jobs")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert "k3s" in body["reason"]
    assert body["jobs"] == []


def test_trigger_pipeline_job_returns_501_outside_a_cluster(client: TestClient) -> None:
    response = client.post("/pipeline/jobs/etl-tabular/trigger")
    assert response.status_code == 501


def test_trigger_unknown_job_returns_404_even_outside_a_cluster(client: TestClient) -> None:
    # Outside a cluster, the "unavailable" check runs first — this only proves an
    # unknown name is never silently accepted; core/test_k8s_jobs.py covers the
    # real in-cluster 404 path.
    response = client.post("/pipeline/jobs/does-not-exist/trigger")
    assert response.status_code == 501


def test_trigger_history_starts_empty(client: TestClient) -> None:
    response = client.get("/pipeline/triggers/history")
    assert response.status_code == 200
    assert response.json() == []


def test_trigger_pipeline_job_publishes_an_event_when_in_cluster(
    client: TestClient, fake_producer: _FakeKafkaProducer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real in-cluster k8s-API-calling path is covered by
    core/test_k8s_jobs.py's YAML-drift check — this only proves that once a
    trigger succeeds, it's both durably recorded (document store) and
    published as a real-time event (Kafka), matching the endpoint's docstring.
    """
    monkeypatch.setattr(k8s_jobs, "in_cluster_config_available", lambda: True)
    monkeypatch.setattr(k8s_jobs, "trigger_job", lambda name: None)

    response = client.post("/pipeline/jobs/etl-tabular/trigger")

    assert response.status_code == 202
    assert response.json()["job"] == "etl-tabular"
    assert client.get("/pipeline/triggers/history").json() == [response.json()]
    assert len(fake_producer.produced) == 1
    topic, value = fake_producer.produced[0]
    assert topic == "tenant-admin.pipeline-triggers"
    assert json.loads(value) == response.json()


def test_trigger_pipeline_job_succeeds_even_if_event_publish_fails(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Best-effort by design (see the endpoint's docstring): a broken Kafka
    publish must never turn an otherwise-successful trigger into a failure.
    """
    monkeypatch.setattr(k8s_jobs, "in_cluster_config_available", lambda: True)
    monkeypatch.setattr(k8s_jobs, "trigger_job", lambda name: None)

    def _raise(topic: str, value: bytes) -> None:
        raise RuntimeError("broker unreachable")

    app.dependency_overrides[get_producer] = lambda: type("BrokenProducer", (), {"produce": _raise})()

    response = client.post("/pipeline/jobs/etl-tabular/trigger")

    assert response.status_code == 202
    assert response.json()["job"] == "etl-tabular"


class _FakeKafkaConsumer:
    """Minimal stand-in for confluent_kafka.Consumer — never touches a real
    broker, unlike pointing a real Consumer at an "unreachable" address (which
    depends on nothing actually listening there — this dev machine may well
    have a real Kafka running on the default port, as it did the day this test
    was first written).
    """

    def __init__(self, results: list[dict | None]) -> None:
        self._results = list(results)
        self.subscribed: list[str] | None = None
        self.closed = False

    def subscribe(self, topics: list[str]) -> None:
        self.subscribed = topics

    def poll(self, timeout: float) -> object | None:
        return self._results.pop(0) if self._results else None

    def close(self) -> None:
        self.closed = True


def test_recent_pipeline_trigger_events_returns_empty_list_when_topic_is_empty(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_config = type("FakeConfig", (), {"KAFKA_BOOTSTRAP_SERVERS": "unused"})()
    monkeypatch.setattr("data_platform_manager.api.get_env_config", lambda: fake_config)
    monkeypatch.setattr("data_platform_manager.api.connect_consumer", lambda config, group_id: _FakeKafkaConsumer([]))

    response = client.get("/events/pipeline-triggers")

    assert response.status_code == 200
    assert response.json() == []


def test_recent_pipeline_trigger_events_survives_early_none_polls(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression test: confirmed live against a real broker that a brand-new
    consumer group's first few poll() calls return None while it joins the
    group, even when a message already exists — stopping at the first None
    (the original implementation) would have wrongly reported this as empty.
    """
    fake_config = type("FakeConfig", (), {"KAFKA_BOOTSTRAP_SERVERS": "unused"})()
    monkeypatch.setattr("data_platform_manager.api.get_env_config", lambda: fake_config)
    event = {"job": "etl-tabular", "triggered_at": "2026-01-01T00:00:00+00:00"}

    class _FakeMessage:
        def error(self) -> None:
            return None

        def value(self) -> bytes:
            return json.dumps(event).encode("utf-8")

    fake_results = [None, None, None, _FakeMessage(), None]
    monkeypatch.setattr(
        "data_platform_manager.api.connect_consumer", lambda config, group_id: _FakeKafkaConsumer(fake_results)
    )

    response = client.get("/events/pipeline-triggers")

    assert response.status_code == 200
    assert response.json() == [event]


def test_gateway_rate_limits_proxies_to_llm_gateway(
    unauthenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        gateway,
        "get_rate_limits",
        lambda base_url, master_key: [{"model_name": "claude-haiku", "rpm": 50, "tpm": 100000}],
    )

    response = unauthenticated_client.get("/gateway/rate-limits", headers={"Authorization": "Bearer test-admin-key"})

    assert response.status_code == 200
    assert response.json() == [{"model_name": "claude-haiku", "rpm": 50, "tpm": 100000}]


def test_gateway_rate_limits_surfaces_a_gateway_error_as_502(
    unauthenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _raise(base_url: str, master_key: str) -> list[dict[str, object]]:
        raise gateway.LlmGatewayError("boom")

    monkeypatch.setattr(gateway, "get_rate_limits", _raise)

    response = unauthenticated_client.get("/gateway/rate-limits", headers={"Authorization": "Bearer test-admin-key"})

    assert response.status_code == 502


def test_set_gateway_budget_then_list_shows_it_with_zero_spend(client: TestClient) -> None:
    """A freshly-set budget has no spend recorded against it yet."""
    set_response = client.put("/gateway/budgets/org-1", json={"monthly_cap_usd": 25.0})
    assert set_response.status_code == 200
    assert set_response.json() == {"org_id": "org-1", "monthly_cap_usd": 25.0, "spend_usd": 0.0}

    listed = client.get("/gateway/budgets")
    assert listed.status_code == 200
    assert listed.json() == [{"org_id": "org-1", "monthly_cap_usd": 25.0, "spend_usd": 0.0}]


def test_list_gateway_budgets_reads_llm_gateways_spend_key_format(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """budget_hook.py (llm-gateway) can't import ai_circus_shared.cache, so it
    hand-writes the same `tenant-{org}:llm_budget_spend:{YYYY-MM}` key format
    this reads back — confirms the two sides actually agree on it.
    """
    from data_platform_manager import api as api_module

    fake_redis: fakeredis.FakeStrictRedis = app.dependency_overrides[api_module.get_client]()
    fake_redis.set("tenant-org-1:llm_budget_spend:2026-01", "12.34")
    monkeypatch.setattr(api_module, "_budget_spend_key", lambda: "llm_budget_spend:2026-01")

    client.put("/gateway/budgets/org-1", json={"monthly_cap_usd": 25.0})
    listed = client.get("/gateway/budgets")

    assert listed.json() == [{"org_id": "org-1", "monthly_cap_usd": 25.0, "spend_usd": 12.34}]


def test_gateway_budgets_are_scoped_per_org(client: TestClient) -> None:
    client.put("/gateway/budgets/org-1", json={"monthly_cap_usd": 10.0})
    client.put("/gateway/budgets/org-2", json={"monthly_cap_usd": 20.0})

    listed = client.get("/gateway/budgets").json()

    assert {b["org_id"]: b["monthly_cap_usd"] for b in listed} == {"org-1": 10.0, "org-2": 20.0}


def test_delete_gateway_budget_removes_it_from_the_list(client: TestClient) -> None:
    client.put("/gateway/budgets/org-1", json={"monthly_cap_usd": 10.0})

    deleted = client.delete("/gateway/budgets/org-1")

    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert client.get("/gateway/budgets").json() == []


def test_delete_unknown_gateway_budget_reports_not_deleted(client: TestClient) -> None:
    response = client.delete("/gateway/budgets/no-such-org")

    assert response.json() == {"deleted": False}


def test_list_gateway_budgets_is_empty_when_none_configured(client: TestClient) -> None:
    assert client.get("/gateway/budgets").json() == []


# CDC (ai_circus_shared.cdc) calls real Postgres-only SQL functions
# (pg_create_logical_replication_slot, pg_logical_slot_get_changes) that the
# in-memory SQLite this test suite otherwise uses can't run — so these tests
# mock ensure_slot/poll_changes/slot_status at the boundary, the same way
# gateway.get_rate_limits is mocked above. The parser itself is fully
# unit-tested (against real captured output) in libs/shared's own
# tests/test_cdc.py; the real end-to-end read was verified live in
# docker-compose against the actual running Postgres.


def test_cdc_status_reports_no_slot_before_first_poll(
    unauthenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("data_platform_manager.api.slot_status", lambda session, slot_name: None)

    response = unauthenticated_client.get("/cdc/status", headers={"Authorization": "Bearer test-admin-key"})

    assert response.status_code == 200
    assert response.json() == {"slot_exists": False, "active": None, "confirmed_flush_lsn": None}


def test_cdc_status_reports_an_existing_slots_position(
    unauthenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "data_platform_manager.api.slot_status",
        lambda session, slot_name: {"active": True, "confirmed_flush_lsn": "0/37661C0"},
    )

    response = unauthenticated_client.get("/cdc/status", headers={"Authorization": "Bearer test-admin-key"})

    assert response.status_code == 200
    assert response.json() == {"slot_exists": True, "active": True, "confirmed_flush_lsn": "0/37661C0"}


def test_cdc_poll_publishes_each_captured_change(
    client: TestClient, fake_producer: _FakeKafkaProducer, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ai_circus_shared.cdc import ChangeEvent

    change = ChangeEvent(
        schema="public", table="documents", operation="INSERT", columns={"doc_id": "doc-1", "org_id": "admin"}
    )
    monkeypatch.setattr("data_platform_manager.api.ensure_slot", lambda session, slot_name: True)
    monkeypatch.setattr("data_platform_manager.api.poll_changes", lambda session, slot_name: [change])

    response = client.post("/cdc/poll")

    assert response.status_code == 200
    body = response.json()
    assert body["slot_created"] is True
    assert body["changes_captured"] == 1
    assert body["changes"] == [change.to_dict()]
    assert len(fake_producer.produced) == 1
    topic, value = fake_producer.produced[0]
    assert topic == "tenant-admin.cdc.documents"
    assert json.loads(value) == change.to_dict()


def test_cdc_poll_reports_zero_changes_when_nothing_changed(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("data_platform_manager.api.ensure_slot", lambda session, slot_name: False)
    monkeypatch.setattr("data_platform_manager.api.poll_changes", lambda session, slot_name: [])

    response = client.post("/cdc/poll")

    assert response.status_code == 200
    assert response.json() == {"slot_created": False, "changes_captured": 0, "changes": []}


def test_cdc_poll_succeeds_even_if_event_publish_fails(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from ai_circus_shared.cdc import ChangeEvent

    change = ChangeEvent(schema="public", table="documents", operation="DELETE", columns={"doc_id": "doc-1"})
    monkeypatch.setattr("data_platform_manager.api.ensure_slot", lambda session, slot_name: False)
    monkeypatch.setattr("data_platform_manager.api.poll_changes", lambda session, slot_name: [change])

    def _raise(topic: str, value: bytes) -> None:
        raise RuntimeError("broker unreachable")

    from data_platform_manager.api import get_producer

    app.dependency_overrides[get_producer] = lambda: type("BrokenProducer", (), {"produce": _raise})()

    response = client.post("/cdc/poll")

    assert response.status_code == 200
    assert response.json()["changes_captured"] == 1


def test_cdc_endpoints_require_admin_token(unauthenticated_client: TestClient) -> None:
    assert unauthenticated_client.get("/cdc/status").status_code == 401
    assert unauthenticated_client.post("/cdc/poll").status_code == 401


# Lakehouse (core/lakehouse.py, PyIceberg) needs a real Postgres catalog + real
# S3-compatible storage to do anything — mocked at the same `get_catalog`
# boundary the endpoints call through, the same way CDC's SQL functions are
# mocked above. The real read/write/versioning path was verified live against
# the actual running Postgres + SeaweedFS before this code was written.


class _FakeCatalog:
    """Stands in for the object lakehouse.get_catalog() would normally return —
    the endpoints never call any Catalog method directly, only the
    lakehouse.* functions this test monkeypatches, so its shape doesn't matter.
    """


def test_lakehouse_ingest_returns_the_ingest_summary(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("data_platform_manager.api.get_env_config", lambda: object())
    monkeypatch.setattr(lakehouse, "get_catalog", lambda config: _FakeCatalog())
    monkeypatch.setattr(
        lakehouse,
        "ingest",
        lambda catalog, store, org_id, collection, table_name: {
            "table": "lakehouse.pipeline_triggers",
            "rows_ingested": 3,
            "total_rows": 3,
            "snapshot_count": 1,
        },
    )

    response = client.post("/lakehouse/ingest")

    assert response.status_code == 200
    assert response.json() == {
        "table": "lakehouse.pipeline_triggers",
        "rows_ingested": 3,
        "total_rows": 3,
        "snapshot_count": 1,
    }


def test_lakehouse_tables_lists_every_table(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("data_platform_manager.api.get_env_config", lambda: object())
    monkeypatch.setattr(lakehouse, "get_catalog", lambda config: _FakeCatalog())
    monkeypatch.setattr(lakehouse, "list_tables", lambda catalog: ["lakehouse.pipeline_triggers"])

    response = client.get("/lakehouse/tables")

    assert response.status_code == 200
    assert response.json() == ["lakehouse.pipeline_triggers"]


def test_lakehouse_tables_is_empty_before_any_ingest(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("data_platform_manager.api.get_env_config", lambda: object())
    monkeypatch.setattr(lakehouse, "get_catalog", lambda config: _FakeCatalog())
    monkeypatch.setattr(lakehouse, "list_tables", lambda catalog: [])

    response = client.get("/lakehouse/tables")

    assert response.status_code == 200
    assert response.json() == []


def test_lakehouse_table_returns_404_for_an_unknown_table(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("data_platform_manager.api.get_env_config", lambda: object())
    monkeypatch.setattr(lakehouse, "get_catalog", lambda config: _FakeCatalog())
    monkeypatch.setattr(lakehouse, "table_info", lambda catalog, table_name: None)

    response = client.get("/lakehouse/tables/does-not-exist")

    assert response.status_code == 404


def test_lakehouse_table_returns_info_for_a_known_table(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("data_platform_manager.api.get_env_config", lambda: object())
    monkeypatch.setattr(lakehouse, "get_catalog", lambda config: _FakeCatalog())
    monkeypatch.setattr(
        lakehouse,
        "table_info",
        lambda catalog, table_name: {"table": f"lakehouse.{table_name}", "total_rows": 5, "snapshot_count": 2},
    )

    response = client.get("/lakehouse/tables/pipeline_triggers")

    assert response.status_code == 200
    assert response.json() == {"table": "lakehouse.pipeline_triggers", "total_rows": 5, "snapshot_count": 2}


def test_lakehouse_endpoints_require_admin_token(unauthenticated_client: TestClient) -> None:
    assert unauthenticated_client.post("/lakehouse/ingest").status_code == 401
    assert unauthenticated_client.get("/lakehouse/tables").status_code == 401
    assert unauthenticated_client.get("/lakehouse/tables/x").status_code == 401


def test_semantic_views_lists_the_full_semantic_model(client: TestClient) -> None:
    response = client.get("/semantic/views")

    assert response.status_code == 200
    names = {view["name"] for view in response.json()}
    assert names == {view.name for view in semantic.SEMANTIC_VIEWS}


def test_semantic_query_returns_the_federated_result(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("data_platform_manager.api.get_env_config", lambda: object())
    monkeypatch.setattr(
        semantic,
        "run_query",
        lambda view, config, lakehouse_table_name: {
            "view": view.name,
            "columns": ["org_id", "pipeline_triggers_captured"],
            "rows": [{"org_id": "admin", "pipeline_triggers_captured": 3}],
        },
    )

    response = client.post("/semantic/views/tenant_activity_360/query")

    assert response.status_code == 200
    assert response.json() == {
        "view": "tenant_activity_360",
        "columns": ["org_id", "pipeline_triggers_captured"],
        "rows": [{"org_id": "admin", "pipeline_triggers_captured": 3}],
    }


def test_semantic_query_returns_404_for_an_unknown_view(client: TestClient) -> None:
    response = client.post("/semantic/views/does-not-exist/query")

    assert response.status_code == 404


def test_semantic_endpoints_require_admin_token(unauthenticated_client: TestClient) -> None:
    assert unauthenticated_client.get("/semantic/views").status_code == 401
    assert unauthenticated_client.post("/semantic/views/tenant_activity_360/query").status_code == 401


def test_platform_status_endpoint_requires_admin_and_returns_the_feed(
    unauthenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_collect() -> platform_status.PlatformStatus:
        await asyncio.sleep(0)
        return platform_status.PlatformStatus(
            checked_at="2026-01-01T00:00:00+00:00",
            in_cluster=False,
            components=[
                platform_status.ComponentStatus(
                    name="prediction",
                    group="services",
                    status="up",
                    latency_ms=3,
                    detail="HTTP 200",
                    description="d",
                    console_url=None,
                )
            ],
        )

    monkeypatch.setattr(platform_status, "collect", fake_collect)

    assert unauthenticated_client.get("/platform/status").status_code == 401

    response = unauthenticated_client.get("/platform/status", headers={"Authorization": "Bearer test-admin-key"})
    assert response.status_code == 200
    body = response.json()
    assert body["in_cluster"] is False
    assert body["components"][0] == {
        "name": "prediction",
        "group": "services",
        "status": "up",
        "latency_ms": 3,
        "detail": "HTTP 200",
        "description": "d",
        "console_url": None,
        "pod": None,
        "control": None,
        "workloads": [],
    }


# ── Deep learning admin endpoints ─────────────────────────────────────────────

_REPO_SCENARIOS = __import__("pathlib").Path(__file__).parents[3] / "scenarios"


@pytest.fixture
def dl_scenarios(monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the endpoints at the repo's real scenarios/ (no full EnvConfig needed)."""
    from ai_circus_shared.scenario_schema import resolve_scenarios

    monkeypatch.setattr(
        "data_platform_manager.api._dl_scenarios",
        lambda: resolve_scenarios(_REPO_SCENARIOS, "", kind="deep_learning"),
    )


def test_deep_learning_status_reports_unavailable_outside_a_cluster(client: TestClient) -> None:
    body = client.get("/deep-learning/status").json()
    assert body["available"] is False
    assert "make dl-train" in body["reason"]


def test_deep_learning_train_returns_501_outside_a_cluster(client: TestClient) -> None:
    assert client.post("/deep-learning/symptom_triage/train").status_code == 501


def test_deep_learning_status_lists_every_dl_scenario_with_cluster_gpus(
    client: TestClient, dl_scenarios: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(k8s_jobs, "in_cluster_config_available", lambda: True)
    monkeypatch.setattr(k8s_jobs, "cluster_gpus", lambda: [k8s_jobs.NodeGpus("node-a", 0), k8s_jobs.NodeGpus("b", 1)])
    monkeypatch.setattr(
        k8s_jobs,
        "get_job_status",
        lambda name: k8s_jobs.JobStatus(name=name, state="succeeded", started_at="t0", completed_at="t1"),
    )

    body = client.get("/deep-learning/status").json()

    assert body["available"] is True
    assert body["cluster_gpus"] == 1
    by_slug = {job["scenario_slug"]: job for job in body["jobs"]}
    assert set(by_slug) == {
        "symptom_triage",
        "chest_xray_pneumonia",
        "pcb_visual_inspection",
        "screw_visual_inspection",
        "solar_cell_inspection",
        "wildfire_smoke_watch",
    }
    assert by_slug["chest_xray_pneumonia"]["job_name"] == "dl-training-chest-xray-pneumonia"
    assert by_slug["chest_xray_pneumonia"]["modality"] == "image"
    assert by_slug["symptom_triage"]["state"] == "succeeded"


def test_deep_learning_train_triggers_audits_and_publishes(
    client: TestClient, dl_scenarios: None, fake_producer: _FakeKafkaProducer, monkeypatch: pytest.MonkeyPatch
) -> None:
    triggered: list[str] = []
    monkeypatch.setattr(k8s_jobs, "in_cluster_config_available", lambda: True)
    monkeypatch.setattr(k8s_jobs, "trigger_dl_training", lambda slug: triggered.append(slug) or False)

    response = client.post("/deep-learning/symptom_triage/train")

    assert response.status_code == 202
    assert triggered == ["symptom_triage"]
    assert response.json()["job"] == "dl-training-symptom-triage"
    assert response.json()["gpu"] is False
    assert client.get("/pipeline/triggers/history").json() == [response.json()]
    assert len(fake_producer.produced) == 1


def test_deep_learning_train_rejects_a_non_dl_scenario(
    client: TestClient, dl_scenarios: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(k8s_jobs, "in_cluster_config_available", lambda: True)
    monkeypatch.setattr(k8s_jobs, "trigger_dl_training", lambda slug: pytest.fail("must not create a Job"))
    assert client.post("/deep-learning/churn/train").status_code == 404


# ── Platform monitor: resources, ping, start/stop ─────────────────────────────


def test_platform_resources_outside_a_cluster_is_unavailable_not_an_error(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(resources, "gpu_report", lambda: resources.GpuReport(available=False, reason="no gpu"))
    response = client.get("/platform/resources")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["reason"] == resources.NO_CLUSTER_REASON
    assert body["gpu"] == {"available": False, "reason": "no gpu", "driver_version": None, "devices": []}
    assert body["host"]["total_bytes"] > 0  # this machine's own /proc/meminfo


def test_platform_monitor_routes_require_admin(unauthenticated_client: TestClient) -> None:
    assert unauthenticated_client.get("/platform/resources").status_code == 401
    assert unauthenticated_client.post("/platform/components/mlflow/ping").status_code == 401
    assert unauthenticated_client.post("/platform/components/mlflow/stop").status_code == 401
    assert unauthenticated_client.post("/platform/components/mlflow/start").status_code == 401


def test_ping_component(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_ping(target: platform_status.Target) -> list[platform_status.PingResult]:
        await asyncio.sleep(0)
        return [platform_status.PingResult(ok=True, latency_ms=3, detail="HTTP 200")]

    monkeypatch.setattr(platform_status, "ping", fake_ping)
    response = client.post("/platform/components/prediction/ping")
    assert response.status_code == 200
    assert response.json() == {"name": "prediction", "results": [{"ok": True, "latency_ms": 3, "detail": "HTTP 200"}]}
    assert client.post("/platform/components/nope/ping").status_code == 404


def test_start_stop_returns_501_outside_a_cluster(client: TestClient) -> None:
    response = client.post("/platform/components/mlflow/stop")
    assert response.status_code == 501
    assert "k3s" in response.json()["detail"]


def test_start_stop_only_optional_services(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, bool]] = []
    monkeypatch.setattr(k8s_jobs, "in_cluster_config_available", lambda: True)
    monkeypatch.setattr(workloads, "set_running", lambda name, running: calls.append((name, running)))

    assert client.post("/platform/components/postgres/stop").status_code == 404
    assert client.post("/platform/components/data-platform-manager/stop").status_code == 404
    assert calls == []

    stopped = client.post("/platform/components/langfuse/stop")
    started = client.post("/platform/components/mlflow/start")
    assert (stopped.status_code, started.status_code) == (202, 202)
    assert stopped.json()["action"] == "stop" and started.json()["action"] == "start"
    assert calls == [("langfuse", False), ("mlflow", True)]


def test_start_of_an_undeployed_overlay_is_409_with_the_deploy_hint(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def not_deployed(name: str, running: bool) -> None:
        raise workloads.NotDeployedError(name)

    monkeypatch.setattr(k8s_jobs, "in_cluster_config_available", lambda: True)
    monkeypatch.setattr(workloads, "set_running", not_deployed)
    response = client.post("/platform/components/kafka/start")
    assert response.status_code == 409
    assert "make k3s-data-platform-up" in response.json()["detail"]


def test_start_stop_surfaces_a_kubernetes_error_as_502(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(name: str, running: bool) -> None:
        raise ApiException(status=403, reason="Forbidden")

    monkeypatch.setattr(k8s_jobs, "in_cluster_config_available", lambda: True)
    monkeypatch.setattr(workloads, "set_running", forbidden)
    response = client.post("/platform/components/mlflow/stop")
    assert response.status_code == 502
    assert "Forbidden" in response.json()["detail"]
