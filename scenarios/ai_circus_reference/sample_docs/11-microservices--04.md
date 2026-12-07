# 11 — Microservices that talk to each other - Concepts

Source: AI Open Training, module 11-microservices (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/README.md

A **circuit breaker** stops calling a service that keeps failing. After 3 failures in a row it
*opens*: calls fail at once, without touching the network. After 15 s it *half-opens* and lets
one call through; success closes it. When a dependency hangs instead of refusing, this turns a
2-second wait on every request into an instant fallback, and gives the struggling service room
to recover.

### The LLM gateway pattern

One service owns everything about LLMs ([`app.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/services/llm-gateway/src/llm_gateway/app.py)):

- **The key.** It lives in `services/llm-gateway/.env`, read by no other service. `services.sh`
  even removes `ANTHROPIC_API_KEY` from the environment of the other three. A test in
  [`tests/test_boundaries.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/tests/test_boundaries.py) fails if any other service's code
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
   variable ([`servicekit/logs.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/shared/servicekit/src/servicekit/logs.py)).
2. Every log line written while serving the request carries it.
3. Every outgoing call sends it as `X-Request-ID`, so the next service logs the same id.

Then one `grep` shows a request's whole path through the system. Module 14 replaces the grep with
a log store and traces, on exactly these ids.

### Liveness, readiness and dependencies

Each service's `/readyz` checks **its own** state only: a loaded model, a loaded index, a seeded
database, a configured provider. It does not check its dependencies. If `crm-api` were "not
ready" whenever `prediction` was down, a prediction outage would take the customer pages down too,
which is exactly what the fallback avoids.
