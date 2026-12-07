# 14 — Observability - Lab

Source: AI Open Training, module 14-observability (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/README.md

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
