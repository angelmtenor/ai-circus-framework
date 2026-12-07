# 11 — Microservices that talk to each other - Challenges

Source: AI Open Training, module 11-microservices (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/README.md

1. **Contract test that fails when prediction changes its response.** Commit prediction's
   `openapi.json` and, in crm-api's tests, check that every field `risk_from_model` reads exists in
   it with the right type. Rename `churn_probability` in prediction and watch it fail.
2. **A cache in crm-api for repeated insights.** Keep each insight for 10 minutes, keyed by
   customer and snapshot date. Do not cache degraded answers. How much do repeated calls cost now?
3. **Rate-limit the LLM gateway per client.** The budget caps tokens per day; add at most 10
   requests per minute per `X-Client-ID` (a token bucket), answering `429` with a `Retry-After`
   header. What should crm-api do with it?
