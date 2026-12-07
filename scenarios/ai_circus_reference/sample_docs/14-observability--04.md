# 14 — Observability - Concepts

Source: AI Open Training, module 14-observability (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/README.md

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
one rule here ([`alerting.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/lab/grafana/alerting.yaml)) fires when any feature's PSI stays
above 0.25 for 30 s. It names the feature and says to check the source data, then retrain. No
data is not an alert: an idle service has not drifted.
