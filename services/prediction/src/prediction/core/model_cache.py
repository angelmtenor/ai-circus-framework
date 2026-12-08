"""
- Title:    Per-(tenant, scenario) model/explainer cache
- Author:   Angel Martinez-Tenor

One `prediction` instance serves every tabular_ml scenario in SCENARIOS, shared by
every tenant of each — the trained pipeline/explainer are loaded from SeaweedFS once per
(source org, scenario_slug) and cached in memory thereafter. app.py `preload`s the shared
fallback org's model of every scenario at start-up (all 13 take ~3 s and ~130 MB), so no
demo's first prediction waits for a download; a tenant with its own model loads it lazily. A per-key
lock avoids a cold-start cache stampede (N concurrent first-requests for the same key
each redundantly hitting SeaweedFS) without needing to convert this service to async. A load
that fails is remembered for LOAD_FAILURE_RETRY_SECONDS, so the callers queued behind it fail
at once (503) instead of each repeating the same failing load.
"""

from __future__ import annotations

import io
import json
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

import joblib
import pandas as pd
from ai_circus_shared.forecasting import MODEL_BACKTEST_KEY, MODEL_FORECAST_KEY, MODEL_FORECASTER_KEY
from ai_circus_shared.network_graph import NetworkGraph
from ai_circus_shared.storage import ObjectStore
from ai_circus_shared.tabular_ml import (
    MODEL_CHALLENGER_EXPLAINER_KEY,
    MODEL_CHALLENGER_PIPELINE_KEY,
    MODEL_CHECKSUMS_METADATA_FIELD,
    MODEL_EXPLAINER_KEY,
    MODEL_METADATA_KEY,
    MODEL_OUT_OF_FOLD_KEY,
    MODEL_PIPELINE_KEY,
    MODEL_PIPELINE_LOWER_KEY,
    MODEL_PIPELINE_UPPER_KEY,
    MODEL_RECOMMENDATIONS_KEY,
    MODEL_SIGNATURE_METADATA_FIELD,
    artifact_checksum,
    checksums_signature_valid,
    model_signing_enabled,
)
from sklearn.pipeline import Pipeline

from prediction.core.forecast import Forecaster
from prediction.core.logger import get_logger

logger = get_logger(__name__)


class ModelUnavailableError(RuntimeError):
    """Base for errors meaning a scenario's model artifacts can't be served right now
    (not yet trained, or corrupt) — as opposed to a bug. api.py registers one handler
    for this base class so callers get a clean 503 instead of an unhandled 500 (which
    would skip CORSMiddleware entirely and surface to the browser as an opaque
    "Failed to fetch").
    """


class CorruptArtifactError(ModelUnavailableError):
    """Raised when a SeaweedFS artifact's bytes don't match its metadata checksum —
    i.e. it was partially overwritten by an interrupted retrain, or corrupted/tampered
    with in storage. Refuse to deserialize it rather than joblib.load()'ing unknown
    bytes.
    """


class ModelNotTrainedError(ModelUnavailableError):
    """Raised when no trained model artifacts exist for a scenario, for either the
    tenant's own org or the shared fallback org (e.g. `training` never ran, or errored
    out, for this scenario) — as opposed to `store.get()` bubbling up a raw SeaweedFS 404.
    """


class ModelLoadError(ModelUnavailableError):
    """Raised when a scenario's artifacts exist and pass their checksums but still can't be
    loaded — e.g. an explainer pickled against a library this image lacks (shap <= 0.52
    explainers reference numba), or SeaweedFS failing mid-download. Wraps the original
    exception so callers get a fast 503 instead of an unhandled 500.
    """


class NotARowModelError(RuntimeError):
    """A forecast scenario has no model that scores independent rows: /predict, the dataset
    evaluation and explainability answer 409 for it (app.py) — its forecast, backtest and
    what-if have their own routes (docs/adr/0016-time-series-forecasting.md).
    """


def _download_checked(
    store: ObjectStore, org_id: str, key: str, checksums: dict[str, str], artifact_name: str
) -> bytes:
    """Download one model artifact and verify it against the metadata's checksum."""
    data = store.get(org_id, key)
    expected = checksums.get(artifact_name)
    if expected is None or artifact_checksum(data) != expected:
        raise CorruptArtifactError(
            f"Checksum mismatch for {artifact_name!r} (org={org_id}, key={key}) — refusing to load it."
        )
    return data


def _load_checked(store: ObjectStore, org_id: str, key: str, checksums: dict[str, str], artifact_name: str) -> Any:
    """Download, checksum-verify, then joblib.load() one model artifact."""
    return joblib.load(io.BytesIO(_download_checked(store, org_id, key, checksums, artifact_name)))


@dataclass(frozen=True)
class ModelArtifacts:
    """One tenant's trained pipeline, SHAP explainer, and training metadata for one scenario.

    `pipeline_lower`/`pipeline_upper` are the 90% prediction-interval models — only
    present for regression scenarios (see training/core/training.py's
    fit_quantile_pipelines()), None otherwise.

    A forecast scenario has no `pipeline`/`explainer` (use `row_pipeline()` where one is
    required): its `forecast`/`backtest` documents, and `forecaster` when the selected
    model can re-forecast a what-if.
    """

    pipeline: Pipeline | None
    explainer: Any
    metadata: dict[str, Any]
    pipeline_lower: Pipeline | None = None
    pipeline_upper: Pipeline | None = None
    # The sentence-embedding text challenger (metadata["challenger"]) — only for
    # free-text scenarios with a model.text_challenger that training could fit.
    challenger_pipeline: Pipeline | None = None
    challenger_explainer: Any = None
    # `model.out_of_fold_scores` scenarios: every row's cross-fitted probability and
    # SHAP contributions (see training.core.training.out_of_fold_scores).
    out_of_fold: dict[str, Any] | None = None
    forecast: dict[str, Any] | None = None
    backtest: dict[str, Any] | None = None
    forecaster: Forecaster | None = None
    # `task_type: recommendation`: every candidate's neighbours of every item.
    recommendations: dict[str, Any] | None = None

    def row_pipeline(self) -> Pipeline:
        """The pipeline that scores rows; NotARowModelError for a forecast scenario."""
        if self.pipeline is None:
            raise NotARowModelError(
                f"{self.metadata.get('scenario_slug', 'This scenario')!r} does not score rows: "
                "use /forecast or /recommend instead."
            )
        return self.pipeline


#: Each entry holds a full sklearn pipeline + SHAP explainer (can be multi-MB) — bound
#: the cache so an ever-growing set of distinct (org, scenario) tenants can't grow this
#: service's memory without limit. Evicts the least-recently-used entry once full.
MAX_CACHED_TENANTS = 64
#: Requester -> source-org memo entries kept before the memo is simply reset.
_MAX_REMEMBERED_SOURCES = 4096
#: Normalized datasets are the largest objects here (up to MAX_DATASET_ROWS rows each).
MAX_CACHED_DATASETS = 8
#: Long enough to cover one Data-tab visit's burst of calls; short enough that a re-run
#: of etl-tabular shows up without restarting this service.
DATASET_TTL_SECONDS = 300.0
#: How long a failed load is remembered: every request for that (org, scenario) in this
#: window fails at once instead of re-downloading and re-unpickling the same broken
#: artifacts one after another behind the per-key lock. Without it a page's burst of calls
#: queued for minutes and exhausted the threadpool, starving every other route.
LOAD_FAILURE_RETRY_SECONDS = 30.0


class ModelCache:
    """Lazily loads and caches `ModelArtifacts` per (org_id, scenario_slug), bounded to
    `MAX_CACHED_TENANTS` entries (LRU eviction).
    """

    def __init__(self, stores: dict[str, ObjectStore], fallback_org_id: str) -> None:
        """Bind this cache to one ObjectStore per loaded scenario_slug (own SeaweedFS bucket each).

        `fallback_org_id` is the tenant (matching training's ORG_ID) every other
        tenant's model lookup falls back to until it has its own artifacts in SeaweedFS —
        without this, any tenant besides the one training actually ran for (e.g. the
        admin/engineering-demo bypass tenants, or a brand-new Keycloak organization) would
        404 on every predict call, contradicting this cache's own "shared by every
        tenant" premise.
        """
        self._stores = stores
        self.fallback_org_id = fallback_org_id
        self._cache: OrderedDict[tuple[str, str], ModelArtifacts] = OrderedDict()
        # Guards every read/write of `self._cache` itself (hit-path bump, insert,
        # eviction). Distinct from the per-key locks below, which only serialize the
        # expensive SeaweedFS load+joblib.load work so concurrent loads of *different*
        # keys don't block each other — without this separate guard, a fast-path hit
        # on one key could run unsynchronized against another key's slow-path
        # eviction (`popitem`), raising a spurious KeyError under concurrent load.
        self._cache_guard = threading.Lock()
        self._locks_guard = threading.Lock()
        self._locks: dict[tuple[str, str], threading.Lock] = {}
        # (requesting org, scenario) -> org whose artifacts it is served; see _source_org.
        self._sources: dict[tuple[str, str], str] = {}
        self._datasets: dict[tuple[str, str], tuple[pd.DataFrame, float]] = {}
        self._graphs: dict[tuple[str, str], tuple[NetworkGraph, float]] = {}
        # (source org, scenario) -> (error class, message, retry-after monotonic time).
        self._failures: dict[tuple[str, str], tuple[type[ModelUnavailableError], str, float]] = {}

    def _lock_for(self, key: tuple[str, str]) -> threading.Lock:
        """Return the same Lock instance for a given key across concurrent callers."""
        with self._locks_guard:
            if key not in self._locks:
                self._locks[key] = threading.Lock()
            return self._locks[key]

    def store_for(self, scenario_slug: str) -> ObjectStore:
        """Return the raw/normalized-dataset ObjectStore bound to this scenario's bucket."""
        return self._stores[scenario_slug]

    def _source_org(self, org_id: str, scenario_slug: str) -> str:
        """The org whose artifacts `org_id` is served: its own once trained, else the
        shared fallback (see __init__). Remembered per requester, so the cache-hit path
        costs no SeaweedFS round-trip.
        """
        requester = (org_id, scenario_slug)
        with self._cache_guard:
            source = self._sources.get(requester)
        if source is not None:
            return source
        store = self._stores[scenario_slug]
        if store.exists(org_id, MODEL_METADATA_KEY):
            source = org_id
        else:
            logger.info(
                "No model artifacts for org={} scenario={} yet — falling back to shared baseline org={}",
                org_id,
                scenario_slug,
                self.fallback_org_id,
            )
            if not store.exists(self.fallback_org_id, MODEL_METADATA_KEY):
                raise ModelNotTrainedError(
                    f"No trained model artifacts for scenario={scenario_slug!r} (org={org_id!r}, "
                    f"fallback org={self.fallback_org_id!r} also has none — has `training` run for it?)."
                )
            source = self.fallback_org_id
        with self._cache_guard:
            if len(self._sources) >= _MAX_REMEMBERED_SOURCES:
                self._sources.clear()
            self._sources[requester] = source
        return source

    def is_trained(self, org_id: str, scenario_slug: str) -> bool:
        """Whether `org_id` would be served a trained model for this scenario (its own, else the
        shared fallback's) — without loading it. Two cheap existence checks at most.
        """
        if scenario_slug not in self._stores:
            return False
        try:
            self._source_org(org_id, scenario_slug)
        except ModelNotTrainedError:
            return False
        return True

    def get(self, org_id: str, scenario_slug: str) -> ModelArtifacts:
        """The tenant's model artifacts for this scenario, loading+caching on first call.

        Cached by the org the artifacts actually come from, not the requester: every
        tenant still on the shared fallback model (admin, engineering-demo, each new
        Keycloak org) shares one in-memory copy instead of loading its own.
        """
        key = (self._source_org(org_id, scenario_slug), scenario_slug)
        with self._cache_guard:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
            self._raise_recent_failure(key)

        with self._lock_for(key):
            with self._cache_guard:  # re-check: another thread may have just populated it
                if key in self._cache:
                    self._cache.move_to_end(key)
                    return self._cache[key]
                self._raise_recent_failure(key)  # ...or just failed to: don't load it again
            try:
                artifacts = self._load(*key)
            except ModelUnavailableError as exc:
                self._remember_failure(key, type(exc), str(exc))
                raise
            except Exception as exc:
                logger.exception("Loading the model of org={} scenario={} failed", *key)
                message = (
                    f"The model of scenario={key[1]!r} (org={key[0]!r}) could not be loaded "
                    f"({type(exc).__name__}); see prediction's logs. Retried in {LOAD_FAILURE_RETRY_SECONDS:.0f} s."
                )
                self._remember_failure(key, ModelLoadError, message)
                raise ModelLoadError(message) from exc
            with self._cache_guard:
                self._failures.pop(key, None)
                if key not in self._cache:
                    if len(self._cache) >= MAX_CACHED_TENANTS:
                        evicted_key, _ = self._cache.popitem(last=False)
                        logger.info("Model cache full — evicted org={} scenario={}", *evicted_key)
                        with self._locks_guard:
                            self._locks.pop(evicted_key, None)
                    self._cache[key] = artifacts
                return self._cache[key]

    def _raise_recent_failure(self, key: tuple[str, str]) -> None:
        """Re-raise a load failure of `key` still inside its retry window. Caller holds _cache_guard."""
        failure = self._failures.get(key)
        if failure is None:
            return
        error_class, message, retry_at = failure
        if time.monotonic() < retry_at:
            raise error_class(message)  # a fresh instance: threads must not share one traceback
        del self._failures[key]

    def _remember_failure(self, key: tuple[str, str], error_class: type[ModelUnavailableError], message: str) -> None:
        """Remember a failed load for LOAD_FAILURE_RETRY_SECONDS (bounded like `_sources`)."""
        with self._cache_guard:
            if len(self._failures) >= _MAX_REMEMBERED_SOURCES:
                self._failures.clear()
            self._failures[key] = (error_class, message, time.monotonic() + LOAD_FAILURE_RETRY_SECONDS)

    def preload(self, scenario_slugs: list[str]) -> int:
        """Load the shared fallback org's model of every scenario now (at start-up), so the
        first real request finds it warm. Best-effort per scenario: one not trained yet (a
        fresh cluster before `make k3s-pipeline`) or unreadable is logged and skipped — it
        loads lazily on its first request instead, exactly as before.

        Returns:
            How many scenarios' models are now cached.
        """
        started = time.perf_counter()
        loaded = 0
        for slug in scenario_slugs:
            try:
                self.get(self.fallback_org_id, slug)
            except ModelUnavailableError as exc:
                logger.info("Not pre-loading scenario={}: {}", slug, exc)
                continue
            except Exception:
                logger.exception("Pre-loading scenario={} failed — its first request will retry", slug)
                continue
            loaded += 1
        logger.success(
            "Pre-loaded {}/{} scenario models in {:.1f}s", loaded, len(scenario_slugs), time.perf_counter() - started
        )
        return loaded

    def _load(self, load_org_id: str, scenario_slug: str) -> ModelArtifacts:
        store = self._stores[scenario_slug]
        logger.info(
            "Loading model artifacts for org={} scenario={} from SeaweedFS (cache miss)", load_org_id, scenario_slug
        )
        # Read metadata first — it's the manifest training writes last, once every
        # artifact below it has been confirmed uploaded — so an interrupted retrain
        # shows up here as a checksum mismatch rather than a silent mix of old/new.
        metadata = json.loads(store.get(load_org_id, MODEL_METADATA_KEY))
        checksums = metadata.get(MODEL_CHECKSUMS_METADATA_FIELD, {})
        if model_signing_enabled() and not checksums_signature_valid(
            checksums, metadata.get(MODEL_SIGNATURE_METADATA_FIELD)
        ):
            # The checksums sit next to the artifacts, so only the signature proves training wrote them.
            raise CorruptArtifactError(
                f"Unsigned or wrongly signed model metadata (org={load_org_id}, scenario={scenario_slug}) — "
                "refusing to load it."
            )
        if metadata.get("task_type") == "forecast":
            return self._load_forecast(store, load_org_id, metadata, checksums)
        if metadata.get("task_type") == "recommendation":
            document = _download_checked(store, load_org_id, MODEL_RECOMMENDATIONS_KEY, checksums, "recommendations")
            return ModelArtifacts(
                pipeline=None, explainer=None, metadata=metadata, recommendations=json.loads(document)
            )
        pipeline = _load_checked(store, load_org_id, MODEL_PIPELINE_KEY, checksums, "pipeline")
        explainer = _load_checked(store, load_org_id, MODEL_EXPLAINER_KEY, checksums, "explainer")
        pipeline_lower = pipeline_upper = None
        if metadata.get("has_intervals") and "pipeline_lower" in checksums and "pipeline_upper" in checksums:
            pipeline_lower = _load_checked(store, load_org_id, MODEL_PIPELINE_LOWER_KEY, checksums, "pipeline_lower")
            pipeline_upper = _load_checked(store, load_org_id, MODEL_PIPELINE_UPPER_KEY, checksums, "pipeline_upper")
        challenger_pipeline = challenger_explainer = None
        if metadata.get("challenger") and "challenger_pipeline" in checksums and "challenger_explainer" in checksums:
            challenger_pipeline = _load_checked(
                store, load_org_id, MODEL_CHALLENGER_PIPELINE_KEY, checksums, "challenger_pipeline"
            )
            challenger_explainer = _load_checked(
                store, load_org_id, MODEL_CHALLENGER_EXPLAINER_KEY, checksums, "challenger_explainer"
            )
        out_of_fold = None
        if "out_of_fold" in checksums:
            out_of_fold = json.loads(
                _download_checked(store, load_org_id, MODEL_OUT_OF_FOLD_KEY, checksums, "out_of_fold")
            )
        return ModelArtifacts(
            pipeline=pipeline,
            explainer=explainer,
            metadata=metadata,
            pipeline_lower=pipeline_lower,
            pipeline_upper=pipeline_upper,
            challenger_pipeline=challenger_pipeline,
            challenger_explainer=challenger_explainer,
            out_of_fold=out_of_fold,
        )

    @staticmethod
    def _load_forecast(
        store: ObjectStore, org_id: str, metadata: dict[str, Any], checksums: dict[str, str]
    ) -> ModelArtifacts:
        """A forecast scenario's checksum-verified documents (and booster, when stored)."""
        forecast = json.loads(_download_checked(store, org_id, MODEL_FORECAST_KEY, checksums, "forecast"))
        backtest = json.loads(_download_checked(store, org_id, MODEL_BACKTEST_KEY, checksums, "backtest"))
        forecaster = None
        if "forecaster" in checksums:
            document = json.loads(_download_checked(store, org_id, MODEL_FORECASTER_KEY, checksums, "forecaster"))
            forecaster = Forecaster.from_document(document)
        return ModelArtifacts(
            pipeline=None,
            explainer=None,
            metadata=metadata,
            forecast=forecast,
            backtest=backtest,
            forecaster=forecaster,
        )

    def dataset(self, org_id: str, scenario_slug: str) -> pd.DataFrame:
        """The tenant's normalized dataset (own copy, else the fallback org's — see
        `dataset.load_normalized`), cached for `DATASET_TTL_SECONDS`: the Data tab calls
        sample, evaluation and explainability back to back, each of which previously
        re-downloaded and re-parsed the same parquet from SeaweedFS. Treat the returned
        frame as read-only — it is shared between requests.
        """
        requester = (org_id, scenario_slug)
        now = time.monotonic()
        with self._cache_guard:
            cached = self._datasets.get(requester)
            if cached is not None and cached[1] > now:
                return cached[0]
        from prediction.core.dataset import load_normalized  # dataset.py imports this module

        df = load_normalized(self._stores[scenario_slug], org_id, self.fallback_org_id)
        with self._cache_guard:
            if len(self._datasets) >= MAX_CACHED_DATASETS:
                self._datasets.pop(min(self._datasets, key=lambda k: self._datasets[k][1]))
            self._datasets[requester] = (df, now + DATASET_TTL_SECONDS)
        return df

    def graph(self, org_id: str, scenario_slug: str) -> NetworkGraph:
        """The tenant's processed network (`dataset.graph`), cached like `dataset()` —
        bounded to MAX_CACHED_DATASETS entries, each for DATASET_TTL_SECONDS.
        """
        requester = (org_id, scenario_slug)
        now = time.monotonic()
        with self._cache_guard:
            cached = self._graphs.get(requester)
            if cached is not None and cached[1] > now:
                return cached[0]
        from prediction.core.dataset import load_graph  # dataset.py imports this module

        graph = load_graph(self._stores[scenario_slug], org_id, self.fallback_org_id)
        with self._cache_guard:
            if len(self._graphs) >= MAX_CACHED_DATASETS:
                self._graphs.pop(min(self._graphs, key=lambda k: self._graphs[k][1]))
            self._graphs[requester] = (graph, now + DATASET_TTL_SECONDS)
        return graph
