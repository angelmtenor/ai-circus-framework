# 14 — Observability - Challenges

Source: AI Open Training, module 14-observability (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/README.md

1. **An alert for LLM spend.** Add a rule to `alerting.yaml` that fires when
   `sum(increase(llm_gateway_cost_USD_total[1h]))` passes a limit. Test it with a tiny limit and
   the fake model's tokens priced by hand.
2. **From a dashboard to a log line.** Make one request slow (for example `docker compose pause
   prediction` for 3 s while you open a page). Find it on the p95 panel, then its trace in Tempo,
   then its log lines in Loki, using only Grafana.
3. **The same bundle on Kubernetes.** In module 16, deploy the stack to the cluster and point the
   services' `OTEL_EXPORTER_OTLP_ENDPOINT` at an OTel collector there.
