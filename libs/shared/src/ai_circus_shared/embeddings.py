"""Pluggable embedding providers, selected at deployment time via env vars.

etl-vectorize (ingestion) and rag-agent (query) both embed text into the same
Qdrant vector space, so both must be built with the identical provider/model — a
mismatch doesn't raise, it just makes cosine similarity search silently return
garbage. `build_embedding_provider` is the single place either service should call
to get one, so switching providers only ever takes an env change plus a re-run of
etl-vectorize (which already drops and recreates each tenant's collection on every
run, so a new vector size needs no separate migration).

"local" runs a sentence-transformers model, but not in this process: it calls
llm-gateway's OpenAI-compatible `/embeddings` route (registered as the `local-embed`
model — see llm-gateway/litellm_config.yaml and llm_gateway/custom_handler.py), the
same way every service already reaches llm-gateway for chat completions. That keeps
torch + sentence-transformers installed in exactly one image instead of once per
caller (etl-vectorize, rag-agent, form-agent all previously imported it directly).

"gemini" and "voyage" go through the same gateway route: llm-gateway's litellm_config.yaml
registers `gemini-embedding-001` and `voyage-3.5-lite` and holds the provider keys, so every
model call — chat or embedding — passes one chokepoint where budgets, policy and tracing
apply (a libs/shared test fails if a service calls a provider host directly). The
document/query task types the providers distinguish travel as the request's extra fields.
"""

from __future__ import annotations

from typing import Protocol

import httpx

from ai_circus_shared.startup import wait_for

# The model_name llm-gateway's litellm_config.yaml registers the local
# sentence-transformers backend under — not a raw HF model id (that's fixed
# gateway-side; see custom_handler.py's DEFAULT_MODEL).
DEFAULT_LOCAL_MODEL = "local-embed"
DEFAULT_GEMINI_MODEL = "gemini-embedding-001"
DEFAULT_VOYAGE_MODEL = "voyage-3.5-lite"

# GatewayEmbeddingProvider's calls are CPU-bound sentence-transformers inference on
# llm-gateway's side (no GPU in this stack), not a fast remote API round-trip like the
# other providers below — encoding a full etl-vectorize corpus batch in one request
# routinely exceeds _HTTP_TIMEOUT_SECONDS even once the model is warm/cached.
_GATEWAY_HTTP_TIMEOUT_SECONDS = 300.0

# At most this many texts per /embeddings request. `local-embed` runs in-process torch
# inside llm-gateway, whose memory grows with the batch: a 27 KB document sent as ~40
# chunks of 800 chars in one request OOM-killed it (then limited to 1536Mi). Callers pass whole
# documents or knowledge graphs, so encode_documents splits them here, never upstream.
DOCUMENT_BATCH_SIZE = 8


class EmbeddingProvider(Protocol):
    """Backs both ingestion and query-time embedding for one provider/model."""

    dimension: int

    def encode_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of document chunks for storage."""
        ...

    def encode_query(self, text: str) -> list[float]:
        """Embed a single search query."""
        ...


def _gateway_starting(exc: Exception) -> bool:
    """llm-gateway not accepting connections yet, or its proxy answering 5xx mid-start."""
    if isinstance(exc, httpx.TransportError):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code >= 500


class GatewayEmbeddingProvider:
    """Embeddings proxied through llm-gateway's OpenAI-compatible `/embeddings` endpoint
    (local sentence-transformers, or a hosted provider the gateway holds the key for)
    instead of being computed or called directly from this process.

    `model_name` must be a `model_name` llm-gateway's litellm_config.yaml actually
    registers (default: "local-embed") — an override that doesn't match fails loudly
    with a 4xx from the gateway rather than silently loading some other model.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model_name: str = DEFAULT_LOCAL_MODEL,
        *,
        probe: bool = True,
        timeout: float = _GATEWAY_HTTP_TIMEOUT_SECONDS,
        document_params: dict[str, str] | None = None,
        query_params: dict[str, str] | None = None,
    ) -> None:
        self._model_name = model_name
        # Provider-specific fields (Gemini `task_type`, Voyage `input_type`) litellm forwards.
        self._document_params = document_params or {}
        self._query_params = query_params or {}
        self._client = httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {api_key}"}, timeout=timeout)
        # Determined by a live probe call rather than hardcoded — see the other
        # providers' constructors for why this class of bug is worth guarding against.
        # Made at service start-up, when llm-gateway (still loading LiteLLM) may not be
        # listening yet — wait for it rather than crash-looping (see startup.py).
        # probe=False (dimension 0 until the first call) is for a client built on a
        # request path, which must fail fast rather than wait for the gateway.
        self.dimension = (
            len(wait_for(lambda: self.encode_query("dimension probe"), what="llm-gateway", retryable=_gateway_starting))
            if probe
            else 0
        )

    def _embed(self, texts: list[str], extra: dict[str, str] | None = None) -> list[list[float]]:
        response = self._client.post("/embeddings", json={"model": self._model_name, "input": texts, **(extra or {})})
        response.raise_for_status()
        return [item["embedding"] for item in response.json()["data"]]

    def encode_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed document chunks for storage, DOCUMENT_BATCH_SIZE per request, in input order."""
        vectors: list[list[float]] = []
        for start in range(0, len(texts), DOCUMENT_BATCH_SIZE):
            vectors += self._embed(texts[start : start + DOCUMENT_BATCH_SIZE], self._document_params)
        return vectors

    def encode_query(self, text: str) -> list[float]:
        """Embed a single search query."""
        return self._embed([text], self._query_params)[0]


def build_embedding_provider(
    provider: str,
    model_name: str | None,
    google_api_key: str | None,
    voyage_api_key: str | None,
    llm_gateway_url: str | None = None,
    llm_gateway_api_key: str | None = None,
) -> EmbeddingProvider:
    """Build the embedding provider named by `provider` ("local" | "gemini" | "voyage").

    All three call llm-gateway (`llm_gateway_url`/`llm_gateway_api_key` are required); the
    provider keys live on the gateway (GOOGLE_API_KEY, VOYAGE_API_KEY), not in the caller.
    `google_api_key`/`voyage_api_key` are accepted for backward compatibility and ignored.
    `model_name` overrides that provider's default gateway model when set. The caller's
    EnvConfig validates `provider` against these three values (see settings.yaml's
    EMBEDDING_PROVIDER regex) — the ValueError branch below is a defense-in-depth fallback.
    """
    del google_api_key, voyage_api_key  # keys are llm-gateway's concern now
    if provider == "local":
        if not llm_gateway_url or not llm_gateway_api_key:
            raise RuntimeError("EMBEDDING_PROVIDER=local requires LLM_GATEWAY_URL and LLM_GATEWAY_API_KEY to be set.")
        return GatewayEmbeddingProvider(llm_gateway_url, llm_gateway_api_key, model_name or DEFAULT_LOCAL_MODEL)
    if provider == "gemini":
        if not llm_gateway_url or not llm_gateway_api_key:
            raise RuntimeError(
                "EMBEDDING_PROVIDER=gemini requires LLM_GATEWAY_URL and LLM_GATEWAY_API_KEY "
                "(and GOOGLE_API_KEY set on llm-gateway)."
            )
        return GatewayEmbeddingProvider(
            llm_gateway_url,
            llm_gateway_api_key,
            model_name or DEFAULT_GEMINI_MODEL,
            document_params={"task_type": "RETRIEVAL_DOCUMENT"},
            query_params={"task_type": "RETRIEVAL_QUERY"},
        )
    if provider == "voyage":
        if not llm_gateway_url or not llm_gateway_api_key:
            raise RuntimeError(
                "EMBEDDING_PROVIDER=voyage requires LLM_GATEWAY_URL and LLM_GATEWAY_API_KEY "
                "(and VOYAGE_API_KEY set on llm-gateway)."
            )
        return GatewayEmbeddingProvider(
            llm_gateway_url,
            llm_gateway_api_key,
            model_name or DEFAULT_VOYAGE_MODEL,
            document_params={"input_type": "document"},
            query_params={"input_type": "query"},
        )
    raise ValueError(f"Unknown EMBEDDING_PROVIDER={provider!r}; must be 'local', 'gemini', or 'voyage'.")
