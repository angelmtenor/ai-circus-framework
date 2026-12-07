# 11 — Microservices that talk to each other - Lab

Source: AI Open Training, module 11-microservices (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/README.md

```text
{
    "scenario": "acme_crm",
    "answer": "…a cited answer, like module 06's, with [1] [3]…",
    "sources": [
        {"rank": 1, "source": "kb/02-billing-and-invoices.md", "section": "Billing and invoices", "text": "…"},
        …
    ],
    "degraded": null
}
```

`/search` returns only the chunks, without an LLM: fast and free. It is what the MCP servers of
module 07 call in module 12. Try it on the other index:

```bash
curl -s localhost:8102/search -H 'content-type: application/json' \
  -d '{"scenario": "course_docs", "query": "What do I need to finish module 04?", "k": 2}' | python3 -m json.tool
```

### Step 4 — The insight: crm-api calls both

```bash
make insight ID=C0754
```

```text
{
    "customer_id": "C0754",
    "name": "Novabase Analytics",
    "as_of": "2026-06-30",
    "risk": {
        "level": "high",
        "method": "model",
        "churn_probability": 0.8003,
        "health_score": null,
        "reasons": [
            "active_ratio_3m = 0.333 (raises the risk, SHAP +1.77)",
            "last_nps = 6 (raises the risk, SHAP +0.53)",
            "features_used_3m = 7 (raises the risk, SHAP +0.52)"
        ]
    },
    "summary": "[fake model] This answer is a placeholder: … The prompt began: You help an account manager at Acme Cloud keep their customers. Customer: Novabase Analytics — business plan, 22 seats, €606 per month…",
    "degraded": []
}
x-request-id: a39a01523f27
```

With a real provider, `summary` holds two sentences on why the account is at risk and a short
draft email. Read the prompt in [`prompts/insight.md`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/services/crm-api/prompts/insight.md):
it passes only the facts the model may use, and the SHAP reasons from `prediction`.

### Step 5 — Break it: fallbacks, the breaker and one id everywhere

Stop `prediction` while the others keep running, and ask again with your own request id:

```bash
make stop S=prediction
curl -s localhost:8100/customers/C0754/insight -H 'X-Request-ID: demo-down' | python3 -m json.tool --no-ensure-ascii
```

```text
{
    …
    "risk": {
        "level": "medium",
        "method": "rules",
        "churn_probability": null,
        "health_score": 50,
        "reasons": ["monthly_active_ratio = 0.333", "support_tickets_90d = 8", "days_since_last_contact = 16", "nps = 6"]
    },
    "summary": "…",
    "degraded": ["prediction: connection refused — used the rule-based health score"]
}
```

`200`, in about 0.1 s, not an error. Now follow that request through every service:

```bash
make trace ID=demo-down
```

```text
{… "service": "crm-api", "request_id": "demo-down", "logger": "servicekit.http", "msg": "prediction POST /predict: attempt 1/2 failed (connection refused), retrying in 0.12 s"}
{… "service": "crm-api", "request_id": "demo-down", "logger": "servicekit.http", "msg": "prediction POST /predict: gave up (connection refused)"}
{… "service": "crm-api", "request_id": "demo-down", "logger": "crm_insight.insight", "msg": "prediction failed for C0754 (connection refused): fallback to rules"}
{… "service": "llm-gateway", "request_id": "demo-down", "logger": "llm_gateway.app", "msg": "crm-api -> fake-model: 152 + 70 tokens", "client": "crm-api", …, "cost_usd": 0.0, …}
{… "service": "llm-gateway", "request_id": "demo-down", "logger": "servicekit.access", "msg": "POST /v1/messages 200", …}
{… "service": "crm-api", "request_id": "demo-down", "logger": "crm_api.access", "msg": "GET /customers/C0754/insight 200", …, "ms": 126.8}
```

Two services, two log files, one id: the retry, the fallback, the gateway call and its cost, and
the final answer.

Call the insight three more times and watch `degraded`:
