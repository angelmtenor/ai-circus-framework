# 12 — A full app with Docker Compose - Lab

Source: AI Open Training, module 12-docker-compose-app (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/README.md

If you leave it, `make ps` shows `crm-api … (unhealthy)` after the health check's retries run out.
Repair it the way the error says, by running the job again:

```bash
docker compose run --rm seed
curl -s http://api.localhost:8080/readyz
curl -s "http://api.localhost:8080/tasks?customer_id=C0754"
```

```text
… crm_api.seed: seeded 789 customers (as of 2026-06-30) into Postgres
{"status":"ready","customers":789,"reason":null}
[{"customer_id":"C0754","title":"Call the sponsor","due_date":"2026-12-10","id":1,…}]
```

The seed replaces the customers and keeps the tasks. `make down` then `make up` keeps them too:
they live in the `pg-data` volume, not in a container.

### Step 4 — The ai profile

```bash
make up-ai
make ps
```

```text
✓ http://localhost:8080
SERVICE       STATE     STATUS
course-mcp    running   Up 45 seconds (healthy)
crm-api       running   Up 50 seconds (healthy)
crm-mcp       running   Up 45 seconds (healthy)
index         exited    Exited (0) 6 seconds ago
llm-gateway   running   Up 53 seconds (healthy)
postgres      running   Up 4 minutes (healthy)
prediction    running   Up 52 seconds (healthy)
proxy         running   Up 4 minutes (healthy)
qdrant        running   Up 3 minutes (healthy)
rag           running   Up 5 seconds (healthy)
…
```

`index` downloads the embedding model once (into the `hf-cache` volume) and writes both scenarios to
Qdrant:

```text
index-1  | {… "msg": "acme_crm: 28 chunks → Qdrant collection 'acme_crm'"}
index-1  | {… "msg": "course_docs: 286 chunks → Qdrant collection 'course_docs'"}
```

Reload the customer page. The summary is back (from the fake model: a placeholder that shows the
prompt arrived). The knowledge-base box is back too. Ask *What can we offer at renewal?*:

```text
[fake model] This answer is a placeholder: … The prompt began: Answer the question using ONLY the numbered sources below. …
[1] kb/03-refunds-and-cancellation.md — Refunds and cancellation > Cancelling
[2] kb/15-faq.md — Frequently asked questions
[3] kb/01-plans-and-pricing.md — Plans and pricing > Price changes
[4] kb/04-discounts-and-retention-offers.md — Discounts and retention offers (internal policy) > Retention offers for at-risk customers
```

The sources are real: Qdrant found them. Only the answer is fake. Follow that one click through
the stack by its request id:

```bash
docker compose --profile ai logs llm-gateway | grep '"msg": "[a-z-]* ->' | tail -2
```

```text
llm-gateway-1  | {… "request_id": "754a9ad00226", … "msg": "crm-api -> fake-model: 163 + 70 tokens", "client": "crm-api", …}
llm-gateway-1  | {… "request_id": "754a9ad00226", … "msg": "rag -> fake-model: 655 + 70 tokens", "client": "rag", …}
```

One page view, two LLM calls, two clients, one request id: web passed it to crm-api and to rag, and
both passed it to the gateway.

> **Use a real model.** Set `LLM_PROVIDER=claude` and `ANTHROPIC_API_KEY=…` in `.env` (or
> `LLM_PROVIDER=ollama`), then `make up-ai` again. Compose recreates only `llm-gateway`, because only
> its environment changed. The key reaches that one container: check it with
> `docker compose exec crm-api env | grep -c ANTHROPIC` (`0`).

### Step 5 — The MCP servers, inside the stack

The two MCP servers are not published either. Ask them from inside the network, by service name,
with a short client that runs in the `crm-mcp` container:

```bash
docker compose exec crm-mcp python - <<'PY'
import asyncio
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
