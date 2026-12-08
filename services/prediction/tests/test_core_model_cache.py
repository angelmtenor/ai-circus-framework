"""Tests for the per-(tenant, scenario) model/explainer cache."""

from __future__ import annotations

import io
import json

import joblib
import pytest
from ai_circus_shared.tabular_ml import (
    MODEL_CHECKSUMS_METADATA_FIELD,
    MODEL_EXPLAINER_KEY,
    MODEL_METADATA_KEY,
    MODEL_OUT_OF_FOLD_KEY,
    MODEL_PIPELINE_KEY,
    artifact_checksum,
)

from prediction.core.model_cache import (
    MAX_CACHED_TENANTS,
    CorruptArtifactError,
    ModelCache,
    ModelLoadError,
    ModelNotTrainedError,
    ModelUnavailableError,
)


class FakeObjectStore:
    """In-memory stand-in for ai_circus_shared.storage.ObjectStore, counting gets."""

    def __init__(self) -> None:
        """Start with an empty object map and a get() call counter."""
        self.objects: dict[tuple[str, str], bytes] = {}
        self.get_calls: list[tuple[str, str]] = []

    def put(self, org_id: str, path: str, data: bytes) -> None:
        """Store bytes under a tenant-scoped path."""
        self.objects[org_id, path] = data

    def get(self, org_id: str, path: str) -> bytes:
        """Retrieve previously stored bytes, recording the call for assertions."""
        self.get_calls.append((org_id, path))
        return self.objects[org_id, path]

    def exists(self, org_id: str, path: str) -> bool:
        """Mirror ObjectStore.exists() against the in-memory object map."""
        return (org_id, path) in self.objects


def _seed(store: FakeObjectStore, org_id: str, model_name: str) -> None:
    pipeline_buffer = io.BytesIO()
    joblib.dump({"fake": "pipeline"}, pipeline_buffer)
    pipeline_bytes = pipeline_buffer.getvalue()
    store.put(org_id, MODEL_PIPELINE_KEY, pipeline_bytes)

    explainer_buffer = io.BytesIO()
    joblib.dump({"fake": "explainer"}, explainer_buffer)
    explainer_bytes = explainer_buffer.getvalue()
    store.put(org_id, MODEL_EXPLAINER_KEY, explainer_bytes)

    metadata = {
        "model_name": model_name,
        MODEL_CHECKSUMS_METADATA_FIELD: {
            "pipeline": artifact_checksum(pipeline_bytes),
            "explainer": artifact_checksum(explainer_bytes),
        },
    }
    store.put(org_id, MODEL_METADATA_KEY, json.dumps(metadata).encode())


@pytest.fixture
def stores() -> dict[str, FakeObjectStore]:
    """One fake store per scenario, each pre-seeded with fake artifacts for org-1."""
    churn_store = FakeObjectStore()
    _seed(churn_store, "org-1", "random_forest")
    mpm_store = FakeObjectStore()
    _seed(mpm_store, "org-1", "logistic_regression")
    return {"churn": churn_store, "mpm": mpm_store}


def test_get_loads_artifacts_on_first_call(stores: dict[str, FakeObjectStore]) -> None:
    """A cache miss loads all three artifacts from the scenario's own store."""
    cache = ModelCache(stores, fallback_org_id="fallback-org")

    artifacts = cache.get("org-1", "churn")

    assert artifacts.pipeline == {"fake": "pipeline"}
    assert artifacts.explainer == {"fake": "explainer"}
    assert artifacts.metadata["model_name"] == "random_forest"
    assert len(stores["churn"].get_calls) == 3


def test_get_caches_across_calls(stores: dict[str, FakeObjectStore]) -> None:
    """A second call for the same (org, scenario) doesn't hit the store again."""
    cache = ModelCache(stores, fallback_org_id="fallback-org")

    cache.get("org-1", "churn")
    cache.get("org-1", "churn")

    assert len(stores["churn"].get_calls) == 3


def test_different_scenarios_are_cached_independently(stores: dict[str, FakeObjectStore]) -> None:
    """Same org, different scenario_slug — each loads from its own store, cached separately."""
    cache = ModelCache(stores, fallback_org_id="fallback-org")

    churn_artifacts = cache.get("org-1", "churn")
    mpm_artifacts = cache.get("org-1", "mpm")

    assert churn_artifacts.metadata["model_name"] == "random_forest"
    assert mpm_artifacts.metadata["model_name"] == "logistic_regression"
    assert len(stores["churn"].get_calls) == 3
    assert len(stores["mpm"].get_calls) == 3


def test_get_evicts_least_recently_used_entry_once_full(stores: dict[str, FakeObjectStore]) -> None:
    """Once MAX_CACHED_TENANTS distinct (org, scenario) pairs are cached, adding one
    more evicts the least-recently-used one instead of growing unbounded.
    """
    churn_store = stores["churn"]
    org_ids = [f"org-{i}" for i in range(MAX_CACHED_TENANTS + 1)]
    for org_id in org_ids:
        _seed(churn_store, org_id, "random_forest")
    cache = ModelCache(stores, fallback_org_id="fallback-org")

    for org_id in org_ids[:-1]:  # fill to exactly MAX_CACHED_TENANTS
        cache.get(org_id, "churn")
    calls_before_overflow = len(churn_store.get_calls)

    cache.get(org_ids[-1], "churn")  # one more than capacity — evicts org_ids[0]

    assert len(cache._cache) == MAX_CACHED_TENANTS
    assert org_ids[0] not in {org for org, _ in cache._cache}
    assert len(churn_store.get_calls) == calls_before_overflow + 3  # the new entry's real load

    cache.get(org_ids[0], "churn")  # evicted — must hit the store again, not just re-cache
    assert len(churn_store.get_calls) == calls_before_overflow + 6


def test_get_moves_entry_to_most_recently_used_on_cache_hit(stores: dict[str, FakeObjectStore]) -> None:
    """Re-fetching an already-cached entry marks it as recently used, so it survives
    eviction even though it was the first one loaded.
    """
    churn_store = stores["churn"]
    org_ids = [f"org-{i}" for i in range(MAX_CACHED_TENANTS + 1)]
    for org_id in org_ids:
        _seed(churn_store, org_id, "random_forest")
    cache = ModelCache(stores, fallback_org_id="fallback-org")

    for org_id in org_ids[:-1]:
        cache.get(org_id, "churn")
    cache.get(org_ids[0], "churn")  # touch the oldest entry again — now most-recent

    cache.get(org_ids[-1], "churn")  # triggers eviction of the *new* least-recently-used

    assert org_ids[0] in {org for org, _ in cache._cache}
    assert org_ids[1] not in {org for org, _ in cache._cache}


def test_get_rejects_pipeline_that_does_not_match_its_checksum(stores: dict[str, FakeObjectStore]) -> None:
    """An interrupted retrain that overwrote the pipeline but not metadata is caught,
    not silently served as a mismatched (old metadata, new pipeline) pair.
    """
    store = stores["churn"]
    tampered = io.BytesIO()
    joblib.dump({"fake": "a different pipeline"}, tampered)
    store.put("org-1", MODEL_PIPELINE_KEY, tampered.getvalue())

    with pytest.raises(CorruptArtifactError):
        ModelCache(stores, fallback_org_id="fallback-org").get("org-1", "churn")


def test_get_falls_back_to_shared_baseline_org_when_tenant_has_no_artifacts(
    stores: dict[str, FakeObjectStore],
) -> None:
    """A tenant with no trained model of its own (e.g. the admin/engineering-demo bypass
    orgs, or a brand-new Keycloak organization) gets the fallback org's artifacts instead
    of a KeyError — this is what makes the cache actually "shared by every tenant."
    """
    cache = ModelCache(stores, fallback_org_id="org-1")

    artifacts = cache.get("new-tenant-with-no-model", "churn")

    assert artifacts.metadata["model_name"] == "random_forest"


def test_get_prefers_the_tenants_own_artifacts_over_the_fallback(stores: dict[str, FakeObjectStore]) -> None:
    """Once a tenant has its own trained artifacts, those are used instead of the fallback."""
    _seed(stores["churn"], "org-2", "gradient_boosting")
    cache = ModelCache(stores, fallback_org_id="org-1")

    artifacts = cache.get("org-2", "churn")

    assert artifacts.metadata["model_name"] == "gradient_boosting"


def test_get_caches_the_fallback_result_under_the_requesting_org(stores: dict[str, FakeObjectStore]) -> None:
    """A fallback load is still cached per-requester — a second call for the same
    org-with-no-model doesn't re-hit the store.
    """
    cache = ModelCache(stores, fallback_org_id="org-1")

    cache.get("new-tenant-with-no-model", "churn")
    calls_after_first = len(stores["churn"].get_calls)
    cache.get("new-tenant-with-no-model", "churn")

    assert len(stores["churn"].get_calls) == calls_after_first


def test_get_raises_model_not_trained_when_neither_tenant_nor_fallback_has_artifacts(
    stores: dict[str, FakeObjectStore],
) -> None:
    """If `training` never ran (or errored out) for a scenario, neither the tenant's
    own org nor the shared fallback org has model artifacts. This must surface as a
    clear ModelNotTrainedError — not a raw, unhandled SeaweedFS 404 (which api.py can't
    turn into a clean HTTP response, since it isn't expecting that exception type).
    """
    empty_store = FakeObjectStore()
    cache = ModelCache({"untrained-scenario": empty_store}, fallback_org_id="fallback-org")

    with pytest.raises(ModelNotTrainedError):
        cache.get("org-1", "untrained-scenario")

    assert empty_store.get_calls == []  # never attempted to load a nonexistent artifact


def test_get_skips_intervals_when_only_one_quantile_checksum_is_present(stores: dict[str, FakeObjectStore]) -> None:
    """has_intervals=True but only pipeline_lower's checksum was recorded (the upper
    write was interrupted) — treated as no intervals, not a crash on a missing key.
    """
    store = stores["churn"]
    metadata = json.loads(store.get("org-1", MODEL_METADATA_KEY))
    metadata["has_intervals"] = True
    metadata[MODEL_CHECKSUMS_METADATA_FIELD]["pipeline_lower"] = "irrelevant-because-never-loaded"
    store.put("org-1", MODEL_METADATA_KEY, json.dumps(metadata).encode())

    artifacts = ModelCache(stores, fallback_org_id="fallback-org").get("org-1", "churn")

    assert artifacts.pipeline_lower is None
    assert artifacts.pipeline_upper is None


def test_tenants_on_the_fallback_model_share_one_in_memory_copy(stores: dict[str, FakeObjectStore]) -> None:
    """admin, engineering-demo and every new org all fall back to the same baseline model —
    it must be loaded (and held in memory) once, not once per tenant.
    """
    cache = ModelCache(stores, fallback_org_id="org-1")

    first = cache.get("admin", "churn")
    calls_after_first = len(stores["churn"].get_calls)
    second = cache.get("engineering-demo", "churn")

    assert first is second
    assert len(stores["churn"].get_calls) == calls_after_first
    assert list(cache._cache) == [("org-1", "churn")]


def test_dataset_is_cached_per_requester_until_its_ttl_expires(
    stores: dict[str, FakeObjectStore], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Data tab's sample/evaluation/explainability calls reuse one parquet download."""
    from prediction.core import dataset as dataset_module
    from prediction.core import model_cache as model_cache_module

    loads: list[str] = []

    def fake_load(_store: object, org_id: str, _fallback: str) -> str:
        loads.append(org_id)
        return f"df-{len(loads)}"

    now = [1000.0]
    monkeypatch.setattr(dataset_module, "load_normalized", fake_load)
    monkeypatch.setattr(model_cache_module.time, "monotonic", lambda: now[0])
    cache = ModelCache(stores, fallback_org_id="org-1")

    assert cache.dataset("org-1", "churn") == "df-1"
    assert cache.dataset("org-1", "churn") == "df-1"
    now[0] += model_cache_module.DATASET_TTL_SECONDS + 1
    assert cache.dataset("org-1", "churn") == "df-2"
    assert loads == ["org-1", "org-1"]


def test_preload_warms_every_trained_scenario_and_skips_the_rest(stores: dict[str, FakeObjectStore]) -> None:
    """Start-up preload: trained scenarios end up cached (no store hit on the first real
    request); an untrained one or a broken store is skipped, never raised.
    """

    class BrokenStore(FakeObjectStore):
        def exists(self, org_id: str, path: str) -> bool:
            raise RuntimeError("SeaweedFS hiccup")

    stores_with_gaps = {**stores, "untrained": FakeObjectStore(), "broken": BrokenStore()}
    cache = ModelCache(stores_with_gaps, fallback_org_id="org-1")  # type: ignore[arg-type]

    assert cache.preload(["churn", "untrained", "broken", "mpm"]) == 2

    calls_after_preload = len(stores["churn"].get_calls)
    cache.get("tenant-without-own-model", "churn")  # served the warm fallback copy
    assert len(stores["churn"].get_calls) == calls_after_preload
    with pytest.raises(ModelNotTrainedError):  # still lazily retried on a real request
        cache.get("org-1", "untrained")


def _plant_unloadable_explainer(store: FakeObjectStore, org_id: str) -> None:
    """An explainer whose checksum is right but whose pickle names a module this image lacks —
    what explainers pickled by shap <= 0.52 did once numba was gone (v1.0.7).
    """
    unloadable = b"cno_such_module_for_this_test\nExplainer\n."  # pickle: GLOBAL + STOP
    store.put(org_id, MODEL_EXPLAINER_KEY, unloadable)
    metadata = json.loads(store.objects[org_id, MODEL_METADATA_KEY])
    metadata[MODEL_CHECKSUMS_METADATA_FIELD]["explainer"] = artifact_checksum(unloadable)
    store.put(org_id, MODEL_METADATA_KEY, json.dumps(metadata).encode())


def test_get_turns_an_unloadable_artifact_into_a_model_load_error_remembered_for_a_while(
    stores: dict[str, FakeObjectStore], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A load that fails for any reason is a ModelUnavailableError (app.py: 503, with CORS), and
    the next requests fail at once without downloading again until the retry window passes.
    """
    from prediction.core import model_cache as model_cache_module

    store = stores["churn"]
    _plant_unloadable_explainer(store, "org-1")
    now = [1000.0]
    monkeypatch.setattr(model_cache_module.time, "monotonic", lambda: now[0])
    cache = ModelCache(stores, fallback_org_id="org-1")

    with pytest.raises(ModelLoadError, match="ModuleNotFoundError") as first:
        cache.get("org-1", "churn")
    assert isinstance(first.value, ModelUnavailableError)
    calls_after_first_attempt = len(store.get_calls)

    for _ in range(5):
        with pytest.raises(ModelLoadError):
            cache.get("org-1", "churn")
    assert len(store.get_calls) == calls_after_first_attempt  # no re-download inside the window

    _seed(store, "org-1", "random_forest")  # fixed (e.g. retrained) — picked up after the window
    now[0] += model_cache_module.LOAD_FAILURE_RETRY_SECONDS + 1
    assert cache.get("org-1", "churn").metadata["model_name"] == "random_forest"
    assert not cache._failures


def test_concurrent_requests_for_a_failing_model_load_it_once_and_all_fail_fast(
    stores: dict[str, FakeObjectStore],
) -> None:
    """The v1.0.7 hang: a page's burst of calls queued behind the per-key lock and each one
    re-ran the slow failing load in turn. Now only the first loads; the rest fail when it does.
    """
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    store = stores["churn"]
    _plant_unloadable_explainer(store, "org-1")
    explainer_downloads: list[float] = []
    release = threading.Event()
    real_get = store.get

    def slow_get(org_id: str, path: str) -> bytes:
        if path == MODEL_EXPLAINER_KEY:
            explainer_downloads.append(time.monotonic())
            release.wait(timeout=5)  # the first load stays in flight until every caller is queued
        return real_get(org_id, path)

    store.get = slow_get  # type: ignore[method-assign]
    cache = ModelCache(stores, fallback_org_id="org-1")
    callers = 8

    def call() -> type[BaseException] | None:
        try:
            cache.get("org-1", "churn")
        except BaseException as exc:
            return type(exc)
        return None

    with ThreadPoolExecutor(max_workers=callers) as pool:
        futures = [pool.submit(call) for _ in range(callers)]
        deadline = time.monotonic() + 5
        while not explainer_downloads and time.monotonic() < deadline:
            time.sleep(0.01)
        time.sleep(0.1)  # let the other callers reach the lock
        release.set()
        started = time.monotonic()
        errors = [future.result(timeout=5) for future in futures]

    assert errors == [ModelLoadError] * callers
    assert len(explainer_downloads) == 1
    assert time.monotonic() - started < 2


def test_get_loads_checksum_verified_out_of_fold_scores(stores: dict[str, FakeObjectStore]) -> None:
    """A model trained with model.out_of_fold_scores carries them; a tampered file is refused."""
    store = stores["churn"]
    scores = {
        "model_name": "lightgbm",
        "folds": 5,
        "roc_auc": 0.8,
        "rows": {"1": {"probability": 0.3, "fold": 0, "contributions": {}}},
    }
    data = json.dumps(scores).encode()
    store.put("org-1", MODEL_OUT_OF_FOLD_KEY, data)
    metadata = json.loads(store.objects["org-1", MODEL_METADATA_KEY])
    metadata[MODEL_CHECKSUMS_METADATA_FIELD]["out_of_fold"] = artifact_checksum(data)
    store.put("org-1", MODEL_METADATA_KEY, json.dumps(metadata).encode())

    assert ModelCache(stores, fallback_org_id="org-1").get("org-1", "churn").out_of_fold == scores
    assert ModelCache(stores, fallback_org_id="org-1").get("org-1", "mpm").out_of_fold is None

    store.put("org-1", MODEL_OUT_OF_FOLD_KEY, b"{}")
    with pytest.raises(CorruptArtifactError, match="out_of_fold"):
        ModelCache(stores, fallback_org_id="org-1").get("org-1", "churn")


def test_graph_is_cached_per_requester_until_its_ttl_expires(
    stores: dict[str, FakeObjectStore], monkeypatch: pytest.MonkeyPatch
) -> None:
    from prediction.core import dataset as dataset_module
    from prediction.core import model_cache as model_cache_module

    loads: list[str] = []

    def fake_load(_store: object, org_id: str, _fallback: str) -> str:
        loads.append(org_id)
        return f"graph-{len(loads)}"

    now = [1000.0]
    monkeypatch.setattr(dataset_module, "load_graph", fake_load)
    monkeypatch.setattr(model_cache_module.time, "monotonic", lambda: now[0])
    cache = ModelCache(stores, fallback_org_id="org-1")

    assert cache.graph("org-1", "churn") == "graph-1"
    assert cache.graph("org-1", "churn") == "graph-1"
    assert cache.graph("org-2", "churn") == "graph-2"  # keyed per requester
    now[0] += model_cache_module.DATASET_TTL_SECONDS + 1
    assert cache.graph("org-1", "churn") == "graph-3"
    for i in range(model_cache_module.MAX_CACHED_DATASETS + 3):
        cache.graph(f"org-{i + 10}", "churn")
    assert len(cache._graphs) <= model_cache_module.MAX_CACHED_DATASETS


def _sign(store: FakeObjectStore, org_id: str) -> None:
    """Re-write the seeded metadata the way training does when MODEL_SIGNING_KEY is set."""
    from ai_circus_shared.tabular_ml import MODEL_SIGNATURE_METADATA_FIELD, sign_checksums

    metadata = json.loads(store.objects[org_id, MODEL_METADATA_KEY])
    metadata[MODEL_SIGNATURE_METADATA_FIELD] = sign_checksums(metadata[MODEL_CHECKSUMS_METADATA_FIELD])
    store.put(org_id, MODEL_METADATA_KEY, json.dumps(metadata).encode())


def test_signing_key_set_refuses_unsigned_metadata(
    stores: dict[str, FakeObjectStore], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A model written before signing was enabled (or planted without the key) is not unpickled."""
    monkeypatch.setenv("MODEL_SIGNING_KEY", "k" * 32)
    with pytest.raises(CorruptArtifactError, match="Unsigned or wrongly signed"):
        ModelCache(stores, fallback_org_id="fallback-org").get("org-1", "churn")


def test_signing_key_set_loads_signed_metadata(
    stores: dict[str, FakeObjectStore], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MODEL_SIGNING_KEY", "k" * 32)
    _sign(stores["churn"], "org-1")
    artifacts = ModelCache(stores, fallback_org_id="fallback-org").get("org-1", "churn")
    assert artifacts.pipeline == {"fake": "pipeline"}


def test_planted_artifact_with_recomputed_checksum_is_refused_without_the_key(
    stores: dict[str, FakeObjectStore], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whoever can write the bucket can swap the pipeline AND its checksum — but not the signature."""
    monkeypatch.setenv("MODEL_SIGNING_KEY", "k" * 32)
    store = stores["churn"]
    _sign(store, "org-1")
    planted = io.BytesIO()
    joblib.dump({"fake": "planted"}, planted)
    store.put("org-1", MODEL_PIPELINE_KEY, planted.getvalue())
    metadata = json.loads(store.objects["org-1", MODEL_METADATA_KEY])
    metadata[MODEL_CHECKSUMS_METADATA_FIELD]["pipeline"] = artifact_checksum(planted.getvalue())
    store.put("org-1", MODEL_METADATA_KEY, json.dumps(metadata).encode())

    with pytest.raises(CorruptArtifactError, match="Unsigned or wrongly signed"):
        ModelCache(stores, fallback_org_id="fallback-org").get("org-1", "churn")
