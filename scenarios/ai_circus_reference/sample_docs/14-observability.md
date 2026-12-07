<!-- AI Open Training, module 14-observability (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/14-observability/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/14-observability.html -->

# 14 — Observability

> **Goal:** see inside the running CRM Copilot: logs, metrics, traces and dashboards, plus the AI-specific signals (LLM latency, tokens, cost and model drift).
>
> **Level 3 (Production) · Rung 3 (Docker Compose), 4 (Kubernetes) · ~4 h · Skills Map 1.5, 2.5**

## Why this matters

In production you cannot attach a debugger. Observability is how you know the system works, find out why it does not, and prove what an AI component did. AI adds signals of its own: token spend, time to first token, judge scores and drift.

Module 11 gave every service JSON logs and one request id across all of them. You could follow a
request with `grep`, one log file at a time. This module adds the other two signals and one
place to look at all three:

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/14-observability.svg" alt="Services under opentelemetry-instrument send OTLP to the lgtm container (collector, Tempo, Prometheus, Loki, Grafana); below, one trace as a span waterfall" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
 web ─▶ crm-api ─▶ prediction          each service, started under `opentelemetry-instrument`,
  │        └─────▶ llm-gateway ◀─ rag  sends traces, metrics and logs (OTLP) ─┐
  └──────────────▶ rag                                                         ▼
                                 [ lgtm ]  OpenTelemetry collector → Tempo (traces)
                                                                   → Prometheus (metrics)
                                                                   → Loki (logs)
                                           Grafana: dashboard + alert ◀──┘   http://grafana.localhost:8080
```

</details>

## Concepts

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

Most of the instrumentation here is **zero-code**. [`compose.otel.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/14-observability/lab/compose.otel.yaml)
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

[`compose.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/14-observability/lab/compose.yaml) merges this override into module 12's file, which is left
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
| `trace_id` in each JSON log line | [`servicekit/logs.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/shared/servicekit/src/servicekit/logs.py) | to join a log line to its trace, even when you read it with `docker compose logs` |
| LLM metrics | [`llm_gateway/telemetry.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/services/llm-gateway/src/llm_gateway/telemetry.py) | only the gateway knows tokens and cost |
| the drift gauge | [`prediction_service/drift.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/services/prediction/src/prediction_service/drift.py) | only the model service sees its inputs |

Without OTel (module 11 on your laptop, the tests) these calls do nothing.

### RED: three numbers per service

For any request-driven service, start with **R**ate (requests per second), **E**rrors (failed
requests per second) and **D**uration (how long they take, as a percentile). They come straight
from `http.server.request.duration`. Use a percentile such as p95 for duration, not the average:
one request in twenty slower than the p95 is a user waiting. An average hides it.

### LLM signals: the GenAI conventions

OTel has [semantic conventions for generative AI](https://opentelemetry.io/docs/specs/semconv/gen-ai/):
agreed names, so that every tool reads the same metrics. The gateway records:

| Metric | Attributes | Shows |
|---|---|---|
| `gen_ai.client.token.usage` | `gen_ai.request.model`, `gen_ai.token.type` (input/output), `client` | tokens per minute, per model, per caller |
| `gen_ai.client.operation.duration` | the same, plus `error.type` when a call failed | LLM latency and error rate per model |
| `llm_gateway.cost` (USD) | the same | estimated spend, from module 05's price list |

The same attributes go on the gateway's span, so a trace shows the model and the tokens of each
call. With a streaming model you would add **time to first token** (what a user feels). The
gateway does not stream (module 11), so it has none.

### Privacy: numbers, not content

Telemetry is copied to more places and kept longer than your database, and more people can read
it. So it holds no prompts, no answers and no customer data: counts, durations, model names,
status codes and ids. The gateway's test checks that no metric attribute contains the prompt.
The automatic instrumentation records URL paths (`/customers/{customer_id}`) and status codes, not
request bodies.

### Model drift with PSI

A model learns from data of one period and is used on another. When the incoming customers stop
looking like the training ones, its predictions get worse, and no error is raised.
**Drift monitoring** watches the inputs for that.

The training job now saves a **reference**: for five key features, the decile edges of the
training rows and the share of rows in each bin. The prediction service keeps the last 200
customers it scored and computes the **Population Stability Index** per feature:

```text
PSI = Σ over bins of (actual% − expected%) × ln(actual% / expected%)

< 0.10 stable · 0.10–0.25 moderate shift · > 0.25 major shift: look at the data, maybe retrain
```

It is exposed at `GET /drift` and as the gauge `model.feature.psi`. Below 100 samples it reports
nothing: with 10 bins, 60 customers give PSI values of 0.4 from noise alone. (We measured it.)

### Alerts someone will act on

An alert should mean "a person must do something now", name the thing, and say what to do. The
one rule here ([`alerting.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/14-observability/lab/grafana/alerting.yaml)) fires when any feature's PSI stays
above 0.25 for 30 s. It names the feature and says to check the source data, then retrain. No
data is not an alert: an idle service has not drifted.

## Lab

```bash
cd ~/ai-open-training/modules/14-observability/lab
make setup
make build
```

`make build` rebuilds module 12's images: the services now carry the OpenTelemetry packages
(servicekit depends on them). Memory: module 12's core and `ai` profiles, plus about 1.1 GB for
the Grafana stack.

### Step 0 — Start the stack

```bash
make up
make ps
```

```text
✓ http://localhost:8080 · Grafana: http://grafana.localhost:8080/d/crm-copilot
SERVICE       STATE     STATUS
course-mcp    running   Up 12 seconds (healthy)
crm-api       running   Up 18 seconds (healthy)
…
lgtm          running   Up 27 seconds (healthy)
…
train         exited    Exited (0) 10 seconds ago
web           running   Up 12 seconds (healthy)
```

`train` runs again even if module 12 already trained a model: the model has no drift reference
yet, and `--if-missing` now looks for both files.

```bash
docker compose logs train | tail -1
```

```text
train-1  | {… "msg": "drift reference → /data/models/reference.json"}
```

### Step 1 — One page view, one trace

Open <http://localhost:8080/customers/C0754>, type a question in the knowledge-base box and
press **Ask**. Then find the page view's trace id in the web app's log:

```bash
docker compose logs web | grep -o '"trace_id": "[0-9a-f]*"' | tail -1
```

In Grafana (<http://grafana.localhost:8080>), open **Explore**, choose **Tempo**, and paste the id.
Our run, as a waterfall (some spans left out):

```text
web          GET /customers/{customer_id}                    303.8 ms
web          GET                                             136.9 ms
crm-api      GET /customers/{customer_id}/insight            133.8 ms
crm-api      POST                                            107.8 ms
prediction   POST /predict                                   105.1 ms
crm-api      POST                                              6.6 ms
llm-gateway  POST /v1/messages                                 4.7 ms
web          GET                                              16.8 ms
crm-api      GET /tasks                                       16.1 ms
web          POST                                            144.8 ms
rag          POST /ask                                       142.3 ms
rag          POST                                             84.4 ms
llm-gateway  POST /v1/messages                                 1.9 ms
34 spans, 5 services
```

Read it like a profiler. The page took 304 ms. The insight took 134 ms, of which `prediction`
took 105 ms (LightGBM and SHAP). The knowledge-base answer took 142 ms, mostly embedding the
question in `rag`. The gateway's spans are short because the fake model answers at once. With
Claude they would be the longest bars. The `GET` and `POST` spans without a path are the httpx
calls going out of a service: the gap between a client span and the server span under it is the
network.

The same id is in every log line of that page view, in each service:

```bash
for s in web crm-api prediction llm-gateway rag; do echo -n "$s: "; docker compose logs $s | grep -c <trace-id>; done
```

```text
web: 1
crm-api: 2
prediction: 2
llm-gateway: 4
rag: 1
```

In Grafana, a span's **Logs for this span** button runs that search in Loki for you.

### Step 2 — The dashboard

Make some traffic:

```bash
make traffic N=200
```

```text
200 pages in 9.9s, status codes: {200: 200}
```

Open **Dashboards → CRM Copilot → CRM Copilot** (<http://grafana.localhost:8080/d/crm-copilot>).
It is provisioned from [`crm-copilot.json`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/14-observability/lab/grafana/crm-copilot.json) and refreshes every
10 s:

| Row | Panels | What to look for |
|---|---|---|
| Services (RED) | requests/s, 5xx errors/s, p95 duration, per service | `crm-api` answers about twice as many requests as `web` (the insight and the tasks); `prediction` is the slowest |
| LLM | tokens per minute by client and type, spend in the last hour, p95 call duration and errors | `crm-api` sends more than twice as many input tokens as output tokens; spend is 0 with the fake model |
| Model | PSI per feature with the 0.25 line; warnings and errors from every service's logs | `active_ratio_3m` sits around 0.2, the others below 0.1 |

The 5xx panel is empty, and that is the point of module 11's fallbacks: stop `llm-gateway` and
the page still answers 200, without a summary. To see errors there, take away `rag`'s vector
store: `docker compose stop qdrant`, then ask the knowledge base three times. The page still
answers 200 (the box says the answer is unavailable), but the panel shows `rag` answering
`POST /ask` with 500, twice. The third time, the web app's circuit breaker (module 11) did not
even call it. `docker compose start qdrant` to repair.

`active_ratio_3m` at about 0.2 is real drift, not a bug. Usage in the scenario falls over time,
and the customers of June 2026 use the product less than the training customers of 2025. Over the
whole test snapshot the PSI is 0.14: a moderate shift, and part of why module 13's retraining
matters.

### Step 3 — Make the model drift

Send the model 150 customers unlike any it learned from: product usage collapsed, many tickets.

```bash
make drift
```

```text
scored 150 unusual customers: {'high': 150}
{
  "window": 200,
  "threshold": 0.25,
  "psi": {
    "active_ratio_3m": 2.7872,
    "sessions_per_user_3m": 2.2973,
    "tickets_3m": 2.3353,
    "last_nps": 2.7037,
    "mrr_eur": 1.0666
  },
  "drifting": ["active_ratio_3m", "sessions_per_user_3m", "tickets_3m", "last_nps", "mrr_eur"]
}
```

Every prediction succeeded, and all 150 came back "high". No error would ever have told you that
something changed. Watch the alert (**Alerting → Alert rules** in Grafana, or the terminal):

```bash
make alerts
```

```text
Model input drift → pending []
…
Model input drift → firing ['active_ratio_3m', 'last_nps', 'mrr_eur', 'sessions_per_user_3m', 'tickets_3m']
```

It goes from `inactive` to `pending` on the first evaluation above 0.25, and to `firing` after 30
more seconds (about 50 s in our run). Send normal traffic again, and the unusual customers leave
the 200-customer window:

```bash
make traffic N=200
make alerts
```

```text
Model input drift → inactive []
```

In production the alert would go to a channel (Grafana's **contact points**: email, Slack, Teams,
PagerDuty). Here it stays in Grafana.

### Step 4 — What it costs

```bash
make stats
```

```text
NAME                        MEM USAGE / LIMIT
crm-copilot-lgtm-1          1.08GiB / 1.5GiB
crm-copilot-rag-1           140MiB / 768MiB
crm-copilot-prediction-1    72MiB / 512MiB
…
```

The `grafana/otel-lgtm` image runs a collector, Prometheus, Tempo, Loki, Pyroscope and Grafana in
one container: perfect for learning and for a laptop, not for production (no high availability,
one disk). In production each part runs on its own, or as a managed service, and only the
`OTEL_EXPORTER_OTLP_ENDPOINT` of the services changes.

### Step 5 — Tests, and clean up

```bash
make check
```

```text
7 passed
✓ check complete
```

The tests need no Docker. They check that every long-running Python service of module 12 runs
under `opentelemetry-instrument` with its own name, that the dashboard queries the metrics the
services really export, and that the alert's threshold is the prediction service's.

The instrumentation itself is tested where it lives, in module 11:
`make -C ../../11-microservices/lab test` (80 passed). Those tests cover the trace id in the log
line, the GenAI metrics read through an in-memory reader (with no prompt in any attribute), and
PSI on similar and shifted data.

```bash
make down    # stop; the data and the telemetry stay in their volumes
make clean   # also delete the volumes
```

## Challenges

1. **An alert for LLM spend.** Add a rule to `alerting.yaml` that fires when
   `sum(increase(llm_gateway_cost_USD_total[1h]))` passes a limit. Test it with a tiny limit and
   the fake model's tokens priced by hand.
2. **From a dashboard to a log line.** Make one request slow (for example `docker compose pause
   prediction` for 3 s while you open a page). Find it on the p95 panel, then its trace in Tempo,
   then its log lines in Loki, using only Grafana.
3. **The same bundle on Kubernetes.** In module 16, deploy the stack to the cluster and point the
   services' `OTEL_EXPORTER_OTLP_ENDPOINT` at an OTel collector there.

## Done when…

- [ ] One user action is visible as a single trace across services
- [ ] A dashboard shows LLM tokens, cost and latency
- [ ] A drift alert fires when you feed unusual data

## Going further

- [OpenTelemetry Python](https://opentelemetry.io/docs/languages/python/) · [zero-code instrumentation](https://opentelemetry.io/docs/zero-code/python/)
- [GenAI semantic conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/)
- [Grafana docker-otel-lgtm](https://github.com/grafana/docker-otel-lgtm)
- [The RED method](https://grafana.com/blog/2018/08/02/the-red-method-how-to-instrument-your-services/)
- [Langfuse](https://langfuse.com/docs): LLM traces with prompts and evaluations, where content is
  allowed and access is controlled
