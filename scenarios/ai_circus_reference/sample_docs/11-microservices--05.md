# 11 — Microservices that talk to each other - Lab

Source: AI Open Training, module 11-microservices (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/README.md

```bash
cd ~/ai-open-training/modules/11-microservices/lab
make setup
```

No API key needed: the gateway starts with the `fake` provider. Ports 8100–8103 must be free.

### Step 0 — Run the jobs

Each service owns a store, and a job fills it:

```bash
make prepare
```

```text
… crm_churn.train: LightGBM (tuned)  PR-AUC 0.609  ROC-AUC 0.892  precision@79 0.62
… crm_churn.train: model → …/lab/output/models/churn_model.joblib
… crm_rag.rag: acme_crm: … chunks from … documents → …/lab/output/indexes/acme_crm
… crm_api.seed: seeded 789 customers (as of 2026-06-30) into …/lab/output/crm.db
✓ ready — next: make run-all
```

It takes a minute or two: `train` runs module 03's pipeline into its own scratch lake, then module
04's training with 10 Optuna trials (module 04 uses 40), and `index` downloads the embedding model
once.

### Step 1 — The prediction service

Start all four services. Each one waits until the previous one answers `/healthz`:

```bash
make run-all
```

```text
  ✓ llm-gateway on http://127.0.0.1:8103
  ✓ prediction on http://127.0.0.1:8101
  ✓ rag on http://127.0.0.1:8102
  ✓ crm-api on http://127.0.0.1:8100
  SERVICE      PORT   LIVE      READY
  llm-gateway  8103   200       {"status":"ready","provider":"fake","models":{"default":"fake-model","fast":"fake-model"}}
  prediction   8101   200       {"status":"ready","model_version":"96cfb998e5a6"}
  rag          8102   200       {"status":"ready","scenarios":["acme_crm","course_docs"]}
  crm-api      8100   200       {"status":"ready","customers":789,"reason":null}
```

`prediction` is stateless: everything it needs comes in the request. Send it a customer by taking
one from crm-api and passing it straight on:

```bash
curl -s localhost:8100/customers/C0754 | curl -s localhost:8101/predict -H 'content-type: application/json' -d @- | python3 -m json.tool
```

```text
{
    "customer_id": "C0754",
    "churn_probability": 0.8003,
    "level": "high",
    "threshold": 0.4…,
    "reasons": [
        {"feature": "active_ratio_3m", "value": 0.333, "impact": 1.77},
        {"feature": "last_nps", "value": 6.0, "impact": 0.53},
        {"feature": "features_used_3m", "value": 7.0, "impact": 0.52}
    ],
    "model_version": "96cfb998e5a6"
}
```

crm-api's customer has more fields than prediction needs (`name`, `as_of`…): they are ignored.
`model_version` is the start of the model file's hash, so every answer says which model gave it.
Open <http://127.0.0.1:8101/docs> and look at the `POST /predict` schema.

### Step 2 — The LLM gateway

```bash
curl -s localhost:8103/v1/messages -H 'content-type: application/json' -H 'X-Client-ID: me' \
  -d '{"model": "fast", "max_tokens": 200, "messages": [{"role": "user", "content": "Say hello"}]}' | python3 -m json.tool
curl -s localhost:8103/v1/usage
```

```text
{
    "id": "msg_fake",
    "type": "message",
    "role": "assistant",
    "model": "fake-model",
    "content": [{"type": "text", "text": "[fake model] This answer is a placeholder: … The prompt began: Say hello…"}],
    …
    "usage": {"input_tokens": 2, "output_tokens": 33}
}
{"daily_budget":200000,"used_today":{"me":35}}
```

Ask for a model that is not routed (`"model": "gpt-9"`): `400`. Now switch to a real model. Edit
`services/llm-gateway/.env` (Claude with your key, or Ollama), then restart only the gateway:

```bash
make stop S=llm-gateway && make start S=llm-gateway
```

Nothing else restarts or changes: that is the point of the gateway. The rest of this lab works
with either the fake or a real provider; real text appears where the fake placeholder was.

### Step 3 — The rag service

```bash
make ask Q="How do I get my money back?"
```
