# 14 — Observability - Lab

Source: AI Open Training, module 14-observability (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/README.md

The instrumentation itself is tested where it lives, in module 11:
`make -C ../../11-microservices/lab test` (80 passed). Those tests cover the trace id in the log
line, the GenAI metrics read through an in-memory reader (with no prompt in any attribute), and
PSI on similar and shifted data.

```bash
make down    # stop; the data and the telemetry stay in their volumes
make clean   # also delete the volumes
```
