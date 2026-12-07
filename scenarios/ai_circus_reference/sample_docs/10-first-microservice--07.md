# 10 — Your first microservice - What comes next

Source: AI Open Training, module 10-first-microservice (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/README.md

Module 11 adds the services `crm-api` calls in the design: `prediction` (the LightGBM model from
module 04), `llm-gateway` and `rag`. Then `GET /customers/{id}/insight` joins them, with the
timeouts and fallbacks from [`architecture.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/architecture.yaml): if
`prediction` is down, the insight falls back to this module's health score.
