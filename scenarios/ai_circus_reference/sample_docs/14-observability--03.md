# 14 — Observability - Concepts

Source: AI Open Training, module 14-observability (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/README.md

### Three signals

| Signal | Answers | Example here |
|---|---|---|
| **Logs** | What happened, in words? | `ALERT run 2026-07-03 blocked…`, `crm-api -> fake-model: 163 + 70 tokens` |
| **Metrics** | How much, how fast, how often, over time? | requests per second, p95 latency, tokens per minute, PSI |
| **Traces** | Where did *this one request* spend its time? | one page view: web → crm-api → prediction + llm-gateway, 34 spans |

They are most useful **joined**: a metric shows that something is slow, a trace shows where, and
the log lines of that trace say why. The join key is the **trace id**, which every log line now
carries next to module 11's request id.

### OpenTelemetry: instrument once, send anywhere

[OpenTelemetry](https://opentelemetry.io/) (OTel) is the standard for producing the three signals:
one API, one wire protocol (OTLP), and exporters for every backend. You instrument your code once
and choose the backend (Grafana, Datadog, Azure Monitor, Honeycomb…) with configuration.

Most of the instrumentation here is **zero-code**. [`compose.otel.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/lab/compose.otel.yaml)
starts each of module 12's services under `opentelemetry-instrument`:

```yaml
crm-api:
  command: ["opentelemetry-instrument", "crm-insight", "serve"]
  environment: {OTEL_SERVICE_NAME: crm-api, OTEL_EXPORTER_OTLP_ENDPOINT: http://lgtm:4318, …}
```

Before the app starts, the wrapper patches FastAPI and httpx. Every request the service answers
becomes a **span**. Every call it makes to another service becomes a child span and sends a
`traceparent` header, so the next service continues the same **trace**. It also records the
standard HTTP metrics (`http.server.request.duration`) and ships the logs. No service code
changed for any of that.

[`compose.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/lab/compose.yaml) merges this override into module 12's file, which is left
unchanged:

```yaml
include:
  - path:
      - ../../12-docker-compose-app/lab/compose.yaml
      - compose.otel.yaml  # merged on top
```

Three small pieces are written by hand, because only the code knows them:

| What | Where | Why by hand |
|---|---|---|
| `trace_id` in each JSON log line | [`servicekit/logs.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/shared/servicekit/src/servicekit/logs.py) | to join a log line to its trace, even when you read it with `docker compose logs` |
| LLM metrics | [`llm_gateway/telemetry.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/services/llm-gateway/src/llm_gateway/telemetry.py) | only the gateway knows tokens and cost |
| the drift gauge | [`prediction_service/drift.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/services/prediction/src/prediction_service/drift.py) | only the model service sees its inputs |

Without OTel (module 11 on your laptop, the tests) these calls do nothing.

### RED: three numbers per service

For any request-driven service, start with **R**ate (requests per second), **E**rrors (failed
requests per second) and **D**uration (how long they take, as a percentile). They come straight
from `http.server.request.duration`. Use a percentile such as p95 for duration, not the average:
one request in twenty slower than the p95 is a user waiting. An average hides it.

### LLM signals: the GenAI conventions

OTel has [semantic conventions for generative AI](https://opentelemetry.io/docs/specs/semconv/gen-ai/):
agreed names, so that every tool reads the same metrics. The gateway records:
