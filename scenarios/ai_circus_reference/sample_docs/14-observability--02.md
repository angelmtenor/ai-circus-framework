# 14 — Observability - Why this matters

Source: AI Open Training, module 14-observability (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/README.md

In production you cannot attach a debugger. Observability is how you know the system works, find out why it does not, and prove what an AI component did. AI adds signals of its own: token spend, time to first token, judge scores and drift.

Module 11 gave every service JSON logs and one request id across all of them. You could follow a
request with `grep`, one log file at a time. This module adds the other two signals and one
place to look at all three:

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/14-observability.svg" alt="Services under opentelemetry-instrument send OTLP to the lgtm container (collector, Tempo, Prometheus, Loki, Grafana); below, one trace as a span waterfall" width="100%"></p>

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
