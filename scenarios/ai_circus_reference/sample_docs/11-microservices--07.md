# 11 — Microservices that talk to each other - Lab

Source: AI Open Training, module 11-microservices (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/README.md

```text
prediction: connection refused — used the rule-based health score
prediction: circuit open (too many recent failures) — used the rule-based health score
```

After three failures in a row the breaker is open: crm-api no longer even tries. Bring
prediction back and keep asking; within 15 s the breaker half-opens, one call succeeds, and
`method` is `model` again:

```bash
make start S=prediction
make insight
```

Now the other arrow. Stop the gateway (`make stop S=llm-gateway`) and ask for the insight: the
risk is from the model, `summary` is `null`, and `degraded` says why. `make ask` still returns
the sources. Start it again with `make start S=llm-gateway`.

Finally, check the key boundary. Even if your shell exports a key, only the gateway sees it:

```bash
make stop-all
ANTHROPIC_API_KEY=sk-demo make run-all >/dev/null
for s in crm-api llm-gateway; do echo "$s: $(tr '\0' '\n' < /proc/$(cat output/run/$s.pid)/environ | grep -c ANTHROPIC_API_KEY)"; done
```

```text
crm-api: 0
llm-gateway: 1
```

### Step 6 — Tests

```bash
make stop-all
make check
```

```text
80 passed · coverage 99%
✓ check complete
```

No service runs during the tests. `crm-api`'s clients talk to fake services through
`httpx.MockTransport`: one answers, one refuses the connection, one times out, one returns `503`.
The tests check each fallback, that a timeout to the gateway is never retried, that one request
id reaches both dependencies, and the committed OpenAPI contract of crm-api v2
([`openapi.json`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/services/crm-api/openapi.json)).
