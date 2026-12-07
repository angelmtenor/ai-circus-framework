# 11 — Microservices that talk to each other - Concepts

Source: AI Open Training, module 11-microservices (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/README.md

### Four services, one workspace

| Service | Owns | Built from | Job (runs before it) |
|---|---|---|---|
| `crm-api` | crm-db | module 10, imported and extended | `seed` |
| `prediction` | the model bundle | module 04's feature builder and training | `train` |
| `rag` | the indexes (files now, Qdrant in module 12) | module 06's chunking and hybrid search | `index` |
| `llm-gateway` | the API key | module 05's idea: one client for Claude and Ollama | — |

The lab is a [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/): one lock
file and one `.venv` for the lab, but each service is its own package under `services/`, with its
own dependencies. `prediction` needs LightGBM; the gateway does not. In module 12 each one becomes
its own small image.

Nothing is copied from earlier modules. `crm-api` v2 builds module 10's app and adds one route;
`prediction` loads module 04's bundle and uses its `FeatureBuilder`, so training and serving
transform features with the same code.

### Service contracts: shared models or not?

Two ways for `crm-api` to know what `prediction` returns:

| | Shared Pydantic models (one package both import) | Each side owns its models |
|---|---|---|
| Pro | One definition, no drift | Services change and deploy independently |
| Con | A change forces both to redeploy together | Drift is possible: catch it with a contract test |

This lab shares only **plumbing** (`shared/servicekit`: logs and the HTTP client), never business
models. `crm-api` reads just the fields it needs from prediction's answer, and `prediction`
ignores fields it does not know in its request. That is the **tolerant reader** rule: be strict in
what you send, lenient in what you accept. Challenge 1 adds the contract test that catches drift.

### Calling another service: timeouts, retries, back-off

[`servicekit/http.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/shared/servicekit/src/servicekit/http.py) wraps
[HTTPX](https://www.python-httpx.org/) with the rules every call needs:

- **A timeout, always.** Without one, a hung service hangs every caller, and then their callers.
  `prediction` gets 2 s: a churn score that takes longer is not worth waiting for.
- **Retries only when safe.** The question is: *could the other side already have done the work?*

| Failure | Retried? | Why |
  |---|---|---|
  | Connection refused | always | the request never arrived |
  | Timeout, `502`/`503`/`504` | only if idempotent | the work may already be done |
  | Any other `4xx`/`5xx` | never | asking again gets the same answer |

`POST /predict` is idempotent (it only computes), so it is retried. `POST /v1/messages` is not
  treated as such: each call spends tokens, so a timeout is not retried.
- **Back-off with jitter.** Wait a little, then twice as long, with some randomness, so a hundred
  clients do not retry at the same instant.
- **Connection reuse.** One `httpx.Client` per dependency, created at startup: no new TCP
  handshake for every request.

### Fallbacks and the circuit breaker

A failed call is not a failed request. `GET /insight` degrades instead
([`insight.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/services/crm-api/src/crm_insight/insight.py)):

| Dependency down | The insight still has… | And says |
|---|---|---|
| `prediction` | the rule-based health score from module 01 | `"prediction: connection refused — used the rule-based health score"` |
| `llm-gateway` | the risk and its reasons | `"llm-gateway: … — no written summary"` |
| both | the rule-based score and its inputs | both lines |

The `degraded` list makes the fallback visible. A silent fallback is a bug nobody will find.
