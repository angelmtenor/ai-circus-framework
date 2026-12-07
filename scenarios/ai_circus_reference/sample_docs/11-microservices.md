<!-- AI Open Training, module 11-microservices (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/11-microservices.html -->

# 11 — Microservices that talk to each other

> **Goal:** split CRM Copilot into small services that call each other reliably: crm-api, prediction, llm-gateway and rag.
>
> **Level 2 (Services and architecture) · Rung 2 (local microservices) · ~3 h · Skills Map 2.3, 2.4**

## Why this matters

Separate services can be deployed, scaled and owned independently, but every network call can now be slow or fail. Building the habits for that (contracts, timeouts, retries, graceful degradation) is what makes a distributed system dependable.

In module 10, `crm-api` was alone. Here it gets the three AI services from the
[module 09 design](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/architecture.yaml), and its first endpoint that needs
them all:

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/11-microservices.svg" alt="crm-api calling crm-db, prediction (2 s, retried) and llm-gateway (90 s, not retried), rag calling the gateway, each with a fallback; beside it, the circuit breaker's closed, open and half-open states" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
            GET /customers/C0754/insight
                        │
                   ┌────▼────┐   reads    ┌────────┐
                   │ crm-api │ ─────────▶ │ crm-db │
                   │  :8100  │            └────────┘
                   └─┬─────┬─┘
     POST /predict   │     │   POST /v1/messages
          2 s ┌──────▼─┐ ┌─▼───────────┐ 90 s       ┌──────────────┐
              │predic- │ │ llm-gateway │ ─────────▶ │ Claude/Ollama│
              │tion    │ │    :8103    │    45 s    └──────────────┘
              │ :8101  │ └─▲───────────┘
              └────────┘   │ POST /v1/messages, 50 s
                     ┌─────┴─┐
                     │  rag  │  POST /search, POST /ask
                     │ :8102 │
                     └───────┘
```

</details>

Every arrow has a **timeout** and a **fallback**, copied from `architecture.yaml`. That is the
whole module: what happens on each arrow when the other side is slow, broken or gone.

## Concepts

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

[`servicekit/http.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/shared/servicekit/src/servicekit/http.py) wraps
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
([`insight.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/services/crm-api/src/crm_insight/insight.py)):

| Dependency down | The insight still has… | And says |
|---|---|---|
| `prediction` | the rule-based health score from module 01 | `"prediction: connection refused — used the rule-based health score"` |
| `llm-gateway` | the risk and its reasons | `"llm-gateway: … — no written summary"` |
| both | the rule-based score and its inputs | both lines |

The `degraded` list makes the fallback visible. A silent fallback is a bug nobody will find.

A **circuit breaker** stops calling a service that keeps failing. After 3 failures in a row it
*opens*: calls fail at once, without touching the network. After 15 s it *half-opens* and lets
one call through; success closes it. When a dependency hangs instead of refusing, this turns a
2-second wait on every request into an instant fallback, and gives the struggling service room
to recover.

### The LLM gateway pattern

One service owns everything about LLMs ([`app.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/services/llm-gateway/src/llm_gateway/app.py)):

- **The key.** It lives in `services/llm-gateway/.env`, read by no other service. `services.sh`
  even removes `ANTHROPIC_API_KEY` from the environment of the other three. A test in
  [`tests/test_boundaries.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/tests/test_boundaries.py) fails if any other service's code
  mentions a provider or a key.
- **Routing.** Clients ask for `"default"` or `"fast"`; the gateway picks the model. Changing
  provider or model is one line in one `.env`.
- **A token budget per client.** `crm-api` and `rag` send `X-Client-ID`; each has 200 000 tokens a
  day. Past it, the gateway answers `429`, and the caller falls back.
- **One log line per call:** client, model, tokens, cost, time. Never the prompt, which may hold
  customer data.

It speaks the **Messages API** (`POST /v1/messages`), so any Anthropic SDK can use it by changing
`base_url`. Chat apps usually speak OpenAI's format instead, so the gateway also answers
`POST /v1/chat/completions` and `GET /v1/models`: it translates to the Messages API and back, and
the request takes the same path (routing, budget, log line). Module 12 plugs a chat app into it. It has three providers: `claude`, `ollama` and `fake`. **`fake` is the default**: a
placeholder answer, no key, no model, so the whole system runs on any laptop. Switch to a real
provider when you want real text.

### Correlation ids across services

Module 10 tagged each request with an id. Now the id must **travel**:

1. The first service takes the caller's `X-Request-ID`, or makes one, and keeps it in a context
   variable ([`servicekit/logs.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/shared/servicekit/src/servicekit/logs.py)).
2. Every log line written while serving the request carries it.
3. Every outgoing call sends it as `X-Request-ID`, so the next service logs the same id.

Then one `grep` shows a request's whole path through the system. Module 14 replaces the grep with
a log store and traces, on exactly these ids.

### Liveness, readiness and dependencies

Each service's `/readyz` checks **its own** state only: a loaded model, a loaded index, a seeded
database, a configured provider. It does not check its dependencies. If `crm-api` were "not
ready" whenever `prediction` was down, a prediction outage would take the customer pages down too,
which is exactly what the fallback avoids.

## Lab

```bash
cd ~/ai-open-training/modules/11-microservices/lab
make setup
```

No API key needed: the gateway starts with the `fake` provider. Ports 8100–8103 must be free.

### Step 0 — Run the jobs

Each service owns a store, and a job fills it:

```bash
make prepare
```

```text
… crm_churn.train: LightGBM (tuned)  PR-AUC 0.609  ROC-AUC 0.892  precision@79 0.62
… crm_churn.train: model → …/lab/output/models/churn_model.joblib
… crm_rag.rag: acme_crm: … chunks from … documents → …/lab/output/indexes/acme_crm
… crm_api.seed: seeded 789 customers (as of 2026-06-30) into …/lab/output/crm.db
✓ ready — next: make run-all
```

It takes a minute or two: `train` runs module 03's pipeline into its own scratch lake, then module
04's training with 10 Optuna trials (module 04 uses 40), and `index` downloads the embedding model
once.

### Step 1 — The prediction service

Start all four services. Each one waits until the previous one answers `/healthz`:

```bash
make run-all
```

```text
  ✓ llm-gateway on http://127.0.0.1:8103
  ✓ prediction on http://127.0.0.1:8101
  ✓ rag on http://127.0.0.1:8102
  ✓ crm-api on http://127.0.0.1:8100
  SERVICE      PORT   LIVE      READY
  llm-gateway  8103   200       {"status":"ready","provider":"fake","models":{"default":"fake-model","fast":"fake-model"}}
  prediction   8101   200       {"status":"ready","model_version":"96cfb998e5a6"}
  rag          8102   200       {"status":"ready","scenarios":["acme_crm","course_docs"]}
  crm-api      8100   200       {"status":"ready","customers":789,"reason":null}
```

`prediction` is stateless: everything it needs comes in the request. Send it a customer by taking
one from crm-api and passing it straight on:

```bash
curl -s localhost:8100/customers/C0754 | curl -s localhost:8101/predict -H 'content-type: application/json' -d @- | python3 -m json.tool
```

```text
{
    "customer_id": "C0754",
    "churn_probability": 0.8003,
    "level": "high",
    "threshold": 0.4…,
    "reasons": [
        {"feature": "active_ratio_3m", "value": 0.333, "impact": 1.77},
        {"feature": "last_nps", "value": 6.0, "impact": 0.53},
        {"feature": "features_used_3m", "value": 7.0, "impact": 0.52}
    ],
    "model_version": "96cfb998e5a6"
}
```

crm-api's customer has more fields than prediction needs (`name`, `as_of`…): they are ignored.
`model_version` is the start of the model file's hash, so every answer says which model gave it.
Open <http://127.0.0.1:8101/docs> and look at the `POST /predict` schema.

### Step 2 — The LLM gateway

```bash
curl -s localhost:8103/v1/messages -H 'content-type: application/json' -H 'X-Client-ID: me' \
  -d '{"model": "fast", "max_tokens": 200, "messages": [{"role": "user", "content": "Say hello"}]}' | python3 -m json.tool
curl -s localhost:8103/v1/usage
```

```text
{
    "id": "msg_fake",
    "type": "message",
    "role": "assistant",
    "model": "fake-model",
    "content": [{"type": "text", "text": "[fake model] This answer is a placeholder: … The prompt began: Say hello…"}],
    …
    "usage": {"input_tokens": 2, "output_tokens": 33}
}
{"daily_budget":200000,"used_today":{"me":35}}
```

Ask for a model that is not routed (`"model": "gpt-9"`): `400`. Now switch to a real model. Edit
`services/llm-gateway/.env` (Claude with your key, or Ollama), then restart only the gateway:

```bash
make stop S=llm-gateway && make start S=llm-gateway
```

Nothing else restarts or changes: that is the point of the gateway. The rest of this lab works
with either the fake or a real provider; real text appears where the fake placeholder was.

### Step 3 — The rag service

```bash
make ask Q="How do I get my money back?"
```

```text
{
    "scenario": "acme_crm",
    "answer": "…a cited answer, like module 06's, with [1] [3]…",
    "sources": [
        {"rank": 1, "source": "kb/02-billing-and-invoices.md", "section": "Billing and invoices", "text": "…"},
        …
    ],
    "degraded": null
}
```

`/search` returns only the chunks, without an LLM: fast and free. It is what the MCP servers of
module 07 call in module 12. Try it on the other index:

```bash
curl -s localhost:8102/search -H 'content-type: application/json' \
  -d '{"scenario": "course_docs", "query": "What do I need to finish module 04?", "k": 2}' | python3 -m json.tool
```

### Step 4 — The insight: crm-api calls both

```bash
make insight ID=C0754
```

```text
{
    "customer_id": "C0754",
    "name": "Novabase Analytics",
    "as_of": "2026-06-30",
    "risk": {
        "level": "high",
        "method": "model",
        "churn_probability": 0.8003,
        "health_score": null,
        "reasons": [
            "active_ratio_3m = 0.333 (raises the risk, SHAP +1.77)",
            "last_nps = 6 (raises the risk, SHAP +0.53)",
            "features_used_3m = 7 (raises the risk, SHAP +0.52)"
        ]
    },
    "summary": "[fake model] This answer is a placeholder: … The prompt began: You help an account manager at Acme Cloud keep their customers. Customer: Novabase Analytics — business plan, 22 seats, €606 per month…",
    "degraded": []
}
x-request-id: a39a01523f27
```

With a real provider, `summary` holds two sentences on why the account is at risk and a short
draft email. Read the prompt in [`prompts/insight.md`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/services/crm-api/prompts/insight.md):
it passes only the facts the model may use, and the SHAP reasons from `prediction`.

### Step 5 — Break it: fallbacks, the breaker and one id everywhere

Stop `prediction` while the others keep running, and ask again with your own request id:

```bash
make stop S=prediction
curl -s localhost:8100/customers/C0754/insight -H 'X-Request-ID: demo-down' | python3 -m json.tool --no-ensure-ascii
```

```text
{
    …
    "risk": {
        "level": "medium",
        "method": "rules",
        "churn_probability": null,
        "health_score": 50,
        "reasons": ["monthly_active_ratio = 0.333", "support_tickets_90d = 8", "days_since_last_contact = 16", "nps = 6"]
    },
    "summary": "…",
    "degraded": ["prediction: connection refused — used the rule-based health score"]
}
```

`200`, in about 0.1 s, not an error. Now follow that request through every service:

```bash
make trace ID=demo-down
```

```text
{… "service": "crm-api", "request_id": "demo-down", "logger": "servicekit.http", "msg": "prediction POST /predict: attempt 1/2 failed (connection refused), retrying in 0.12 s"}
{… "service": "crm-api", "request_id": "demo-down", "logger": "servicekit.http", "msg": "prediction POST /predict: gave up (connection refused)"}
{… "service": "crm-api", "request_id": "demo-down", "logger": "crm_insight.insight", "msg": "prediction failed for C0754 (connection refused): fallback to rules"}
{… "service": "llm-gateway", "request_id": "demo-down", "logger": "llm_gateway.app", "msg": "crm-api -> fake-model: 152 + 70 tokens", "client": "crm-api", …, "cost_usd": 0.0, …}
{… "service": "llm-gateway", "request_id": "demo-down", "logger": "servicekit.access", "msg": "POST /v1/messages 200", …}
{… "service": "crm-api", "request_id": "demo-down", "logger": "crm_api.access", "msg": "GET /customers/C0754/insight 200", …, "ms": 126.8}
```

Two services, two log files, one id: the retry, the fallback, the gateway call and its cost, and
the final answer.

Call the insight three more times and watch `degraded`:

```text
prediction: connection refused — used the rule-based health score
prediction: circuit open (too many recent failures) — used the rule-based health score
```

After three failures in a row the breaker is open: crm-api no longer even tries. Bring
prediction back and keep asking; within 15 s the breaker half-opens, one call succeeds, and
`method` is `model` again:

```bash
make start S=prediction
make insight
```

Now the other arrow. Stop the gateway (`make stop S=llm-gateway`) and ask for the insight: the
risk is from the model, `summary` is `null`, and `degraded` says why. `make ask` still returns
the sources. Start it again with `make start S=llm-gateway`.

Finally, check the key boundary. Even if your shell exports a key, only the gateway sees it:

```bash
make stop-all
ANTHROPIC_API_KEY=sk-demo make run-all >/dev/null
for s in crm-api llm-gateway; do echo "$s: $(tr '\0' '\n' < /proc/$(cat output/run/$s.pid)/environ | grep -c ANTHROPIC_API_KEY)"; done
```

```text
crm-api: 0
llm-gateway: 1
```

### Step 6 — Tests

```bash
make stop-all
make check
```

```text
80 passed · coverage 99%
✓ check complete
```

No service runs during the tests. `crm-api`'s clients talk to fake services through
`httpx.MockTransport`: one answers, one refuses the connection, one times out, one returns `503`.
The tests check each fallback, that a timeout to the gateway is never retried, that one request
id reaches both dependencies, and the committed OpenAPI contract of crm-api v2
([`openapi.json`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/services/crm-api/openapi.json)).

## What comes next

Four terminals' worth of processes started by a shell script is as far as rung 2 goes. Module 12
puts each service in its own image and starts the whole system, with Postgres, a vector database,
a web app, a chat app and a reverse proxy, with one `docker compose up`.

## Challenges

1. **Contract test that fails when prediction changes its response.** Commit prediction's
   `openapi.json` and, in crm-api's tests, check that every field `risk_from_model` reads exists in
   it with the right type. Rename `churn_probability` in prediction and watch it fail.
2. **A cache in crm-api for repeated insights.** Keep each insight for 10 minutes, keyed by
   customer and snapshot date. Do not cache degraded answers. How much do repeated calls cost now?
3. **Rate-limit the LLM gateway per client.** The budget caps tokens per day; add at most 10
   requests per minute per `X-Client-ID` (a token bucket), answering `429` with a `Retry-After`
   header. What should crm-api do with it?

## Done when…

- [ ] All services start with one command and pass their tests
- [ ] Stopping prediction degrades the insight instead of failing it
- [ ] No service except the gateway holds an LLM API key

## Going further

- [HTTPX](https://www.python-httpx.org/) · [HTTPX timeouts](https://www.python-httpx.org/advanced/timeouts/)
- [Microservices patterns](https://microservices.io/patterns/)
- [Circuit breaker (Martin Fowler)](https://martinfowler.com/bliki/CircuitBreaker.html)
- [Timeouts, retries and backoff with jitter (Amazon Builders' Library)](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
- [Tolerant reader (Martin Fowler)](https://martinfowler.com/bliki/TolerantReader.html)
- [uv workspaces](https://docs.astral.sh/uv/concepts/projects/workspaces/)
- [LiteLLM](https://github.com/BerriAI/litellm): an off-the-shelf version of the `llm-gateway` you built. One OpenAI-compatible
  door to 100+ providers and local models, with keys, budgets, fallbacks and spend tracking.
  [AI Open Framework](https://github.com/angelmtenor/ai-circus-framework) runs it as its only path to a model.
