<!-- AI Open Training, module 12-docker-compose-app (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/12-docker-compose-app/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/12-docker-compose-app.html -->

# 12 — A full app with Docker Compose

> **Goal:** run the whole CRM Copilot with one command: databases, services, a web UI and a reverse proxy, in Docker Compose.
>
> **Level 2 (Services and architecture) · Rung 3 (Docker Compose) · ~4 h · Skills Map 2.1, 2.2, 2.3, 2.5**

## Why this matters

Compose is where a set of services becomes an application anyone can start. It is the bridge between your laptop and Kubernetes, and for many internal tools it is all the infrastructure they ever need.

Module 11 ran four processes with a shell script, on your Python, with files for storage. This
module runs the complete design of [module 09](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/architecture.yaml), every
box, each in its own container:

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/12-docker-compose-app.svg" alt="Three host names reach the Caddy proxy, the only published port; on the private network, every service of the design, its volumes and the seed, train and index jobs, coloured by Compose profile" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
                          http://localhost:8080   http://chat.localhost:8080   http://api.localhost:8080
                                       └───────────────────┬──────────────────────────┘
edge                                                   [ proxy ]  Caddy, the only published port
                                         ┌─────────────────┼───────────────────┐
apps                                  [ web ]           [ chat ]  Open WebUI   │
                                         │              │      └── MCP ──┐     │
                                         │              │      [ crm-mcp ] [ course-mcp ]
domain                                [ crm-api ] ◀─────┼──────────┘           │
                                       │    │   └──────────────┐               │
ai                          [ prediction ] [ llm-gateway ] ◀── [ rag ] ◀───────┘
state              (postgres)   (models)        │            (qdrant)
jobs                 seed        train          ▼             index
                                          Claude / Ollama / fake
```

</details>

Two things change inside the services, and nothing else:

- `crm-api` keeps its data in **Postgres** instead of a SQLite file. Module 10's
  [`db.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/lab/src/crm_api/db.py) already speaks both; one environment
  variable, `CRM_API_DB_URL`, picks it.
- `rag` keeps its vectors in **Qdrant**, a vector database, instead of `.npy` files.
  `RAG_QDRANT_URL` picks it ([`vectors.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/11-microservices/lab/services/rag/src/rag_service/vectors.py)).

New in this module: `web` (the pages), the two MCP servers of module 07 as services, the chat app,
and the proxy.

## Concepts

### A Compose file in five words: services, networks, volumes, environment, secrets

[`compose.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/12-docker-compose-app/lab/compose.yaml) describes the whole system as data:

```yaml
crm-api:
  build: {context: ../../.., dockerfile: modules/12-docker-compose-app/lab/Dockerfile,
          args: {LAB: 11-microservices, PACKAGE: crm-insight}}
  image: crm-copilot/crm-api:dev
  command: ["crm-insight", "serve"]
  environment:
    CRM_API_DB_URL: postgresql://crm:${POSTGRES_PASSWORD}@postgres/crm
    CRM_API_PREDICTION_URL: http://prediction:8101
  healthcheck:
    test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/readyz', timeout=2)"]
  depends_on:
    seed: {condition: service_completed_successfully}
  mem_limit: 256m
```

- **Services** are containers. Each one finds the others **by name** on the stack's private
  network: `http://prediction:8101`, `postgres`. No IP addresses, no `localhost` (inside a
  container, `localhost` is the container itself).
- **Volumes** keep state when containers are replaced: `pg-data`, `qdrant-data`, `models`, the
  embedding model cache and the chat app's data. `make down` keeps them; `make clean` deletes them.
- **Environment** is the only thing that differs between rung 2 and rung 3. The code is the same.
- **Secrets** come from `.env`, which `make setup` creates with random values and git ignores.
  `compose.yaml` only says `${POSTGRES_PASSWORD}`. A test fails if anyone writes a secret into it.

### One Dockerfile for every Python service

[`Dockerfile`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/12-docker-compose-app/lab/Dockerfile) is module 10's (pinned base, multi-stage, non-root, no uv in the
runtime image) with two build arguments: `LAB` (which uv workspace) and `PACKAGE` (which member).
`uv sync --package prediction-service` installs only that service and its own dependencies, so
`prediction` carries LightGBM and the gateway does not. Compose builds six images from it.

### Start-up order done right: health checks and `depends_on`

`depends_on: [postgres]` only waits for the container to *start*, not for Postgres to accept
connections. Conditions fix that:

| Condition | Waits until | Used for |
|---|---|---|
| `service_healthy` | the dependency's health check passes | crm-api waits for postgres; web waits for crm-api |
| `service_completed_successfully` | a one-shot job exited with 0 | crm-api waits for `seed`, prediction for `train`, rag for `index` |
| `service_started` | the container started | rarely what you want |

Each health check asks the service's own **readiness** (`/readyz`), so "healthy" means "can serve",
not just "the process exists". And `crm-api` does **not** depend on `prediction` or `llm-gateway`:
it has fallbacks for both (module 11), so it should not wait for them.

### Jobs: seed, train and index

The three jobs of module 11 become one-shot containers that run before their service:

| Job | Writes | Runs again on `up`? |
|---|---|---|
| `seed` | the customers table in Postgres | yes: idempotent and fast, and it keeps the tasks |
| `train` | the model bundle, in the `models` volume | only if no model is there (`--if-missing`) |
| `index` | both scenarios' collections in Qdrant | only if missing (`--if-missing`) |

### The proxy: one door

[Caddy](https://caddyserver.com/) is the only container with a published port. It routes by host
name ([`Caddyfile`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/12-docker-compose-app/lab/Caddyfile)): `localhost` to the web app, `chat.localhost` to the chat,
`api.localhost` to crm-api. Browsers and curl send every `*.localhost` name to your own machine.
Everything else (Postgres, Qdrant, the model service, the gateway) is unreachable from outside the
stack. The port is 8080 because 80 is often taken; change `PROXY_PORT` in `.env`.

### Profiles: run what your laptop can hold

| Command | Profile | Adds | Memory (measured below) |
|---|---|---|---|
| `make up` | core | postgres, crm-api, prediction, web, proxy | about 450 MB |
| `make up-ai` | `ai` | llm-gateway, qdrant, rag, crm-mcp, course-mcp | about 700 MB more |
| `make up-all` | `chat` | Open WebUI (needs the `ai` part) | about 900 MB more |

In core, the insight has no written summary and the knowledge-base box is hidden: the fallbacks
from module 11, now at the scale of a whole profile.

### The chat app, wired to the MCP servers

[Open WebUI](https://docs.openwebui.com/) talks to the LLM gateway through its OpenAI-compatible
door (`/v1/chat/completions`, added in module 11), so the gateway still holds the only key, counts
the chat's tokens under the client name `chat`, and logs every call. Its two tool servers are the
MCP servers of module 07, now as services that call crm-api and rag over HTTP. The chat finds
them by service name, `http://crm-mcp:8001/mcp` and `http://course-mcp:8002/mcp`, configured in
`compose.yaml` (`TOOL_SERVER_CONNECTIONS`).

[LibreChat](https://www.librechat.ai/docs) is the alternative: it also speaks MCP and OpenAI's
format, but needs MongoDB next to it.

## Lab

```bash
cd ~/ai-open-training/modules/12-docker-compose-app/lab
make setup
```

`make setup` creates `.venv` (for the tests) and `.env`, with a random `POSTGRES_PASSWORD` and
`WEBUI_SECRET_KEY`. You need Docker with Compose v2 and about 10 GB of disk for the images. No API
key: the gateway starts with the `fake` provider.

### Step 0 — Build the images

```bash
make build
```

```text
 Image crm-copilot/web:dev Built
 Image crm-copilot/mcp:dev Built
 Image crm-copilot/llm-gateway:dev Built
 Image crm-copilot/crm-api:dev Built
 Image crm-copilot/rag:dev Built
 Image crm-copilot/prediction:dev Built
```

The first build takes several minutes; later builds reuse the cached layers. Look at what one
Dockerfile made:

```bash
docker images 'crm-copilot/*' --format '{{.Repository}}  {{.Size}}'
```

```text
crm-copilot/web          226MB
crm-copilot/mcp          259MB
crm-copilot/llm-gateway  272MB
crm-copilot/crm-api      584MB
crm-copilot/rag          608MB
crm-copilot/prediction   1.25GB
```

Each image holds only its package's dependencies: `web` has no pandas, the gateway has no LightGBM.
`prediction` is the biggest because it carries module 04's whole training stack (it also runs the
`train` job).

### Step 1 — The core profile

```bash
make up
make ps
```

```text
✓ http://localhost:8080
SERVICE      STATE     STATUS
crm-api      running   Up 17 seconds (healthy)
postgres     running   Up 26 seconds (healthy)
prediction   running   Up 12 seconds (healthy)
proxy        running   Up 6 seconds (healthy)
seed         exited    Exited (0) 17 seconds ago
train        exited    Exited (0) 13 seconds ago
web          running   Up 11 seconds (healthy)
```

`--wait` returns only when every service is healthy. Read the order in the timestamps: postgres
first, then the two jobs, then crm-api (after `seed`) and prediction (after `train`), then web and
the proxy. The jobs say `Exited (0)`: that is success, not a crash.

```bash
docker compose logs train | tail -3
```

```text
train-1  | {… "msg": "LightGBM (tuned)             PR-AUC 0.609  ROC-AUC 0.892  precision@79 0.62"}
train-1  | {… "msg": "LightGBM (tuned) on train    PR-AUC 0.797  ROC-AUC 0.950  precision@79 0.99"}
train-1  | {… "msg": "model → /data/models/churn_model.joblib"}
```

Same pipeline, same numbers as module 11, now inside a container and into a volume.

### Step 2 — One door: the proxy

Open <http://localhost:8080>: the customers, with a search box. Open one (try C0754) and add a task. Then
check the API through the same door:

```bash
make smoke
```

```text
✓ web
{"status":"ready","customers":789,"reason":null}
{
    "customer_id": "C0754",
    "name": "Novabase Analytics",
    "as_of": "2026-06-30",
    "risk": {
        "level": "high",
        "method": "model",
        "churn_probability": 0.8003,
        …
    },
    "summary": null,
    "degraded": [
        "llm-gateway: connection refused — no written summary"
    ]
}
```

The 789 customers now live in Postgres, and the risk comes from the model. The gateway is not
running in this profile, so crm-api says so and answers anyway. The customer page shows the same
"Degraded" note and hides the knowledge-base box.

Now try to reach something that is not behind the proxy:

```bash
curl -s localhost:5432 || echo "no route: postgres is not published"
curl -s localhost:8101/healthz || echo "no route: prediction is not published"
```

### Step 3 — Break a health check, and repair it with a job

Readiness is what keeps traffic away from a service that cannot serve. Remove its data:

```bash
docker compose exec postgres psql -U crm -d crm -c "DROP TABLE customers;"
curl -s http://api.localhost:8080/readyz
```

```text
DROP TABLE
{"status":"not ready","customers":0,"reason":"no customers — run the seed job"}
```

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

async def main():
    async with streamable_http_client("http://crm-mcp:8001/mcp") as (read, write, *_):
        async with ClientSession(read, write) as s:
            await s.initialize()
            print([t.name for t in (await s.list_tools()).tools])
            r = await s.call_tool("get_account", {"customer_id": "C0754"})
            print(r.content[0].text[:120])

asyncio.run(main())
PY
```

```text
['search_customers', 'get_account', 'list_tasks', 'search_knowledge_base', 'create_task']
{"customer_id": "C0754", "name": "Novabase Analytics", "plan": "business", "seats": 22, "mrr_eur": 606.1, …
```

Module 07's tools, now over HTTP: `get_account` called crm-api, which called prediction.

### Step 6 — The chat app

Only if you have the memory (see the profile table above):

```bash
make up-all
```

```text
✓ http://localhost:8080 and http://chat.localhost:8080
```

Open <http://chat.localhost:8080>. There is no sign-in (one user on your laptop). The model list has
the gateway's two aliases, `default` and `fast`. In the tools menu next to the message box, turn
on **Acme CRM** and ask *What is the churn risk of customer C0754?* With the fake provider the
answer shows what the gateway received:

```text
[fake model] This answer is a placeholder: … The prompt began: What is the churn risk of customer C0754?… Tools offered: crm_search_customers, crm_get_account, crm_list_tasks, crm_search_knowledge_base, crm_create_task.
```

That is the wiring, proved without a key: Open WebUI read the tools from `crm-mcp` and offered them
to the model through the gateway. With a real model (Claude or a tool-capable Ollama model), the
model calls `crm_get_account`, Open WebUI runs it on the MCP server, and the answer cites the 80%
and the reasons. The gateway logs each round under the client `chat`.

### Step 7 — What it costs

```bash
make stats
```

```text
NAME                        MEM USAGE / LIMIT
crm-copilot-chat-1          888MiB / 1.5GiB
crm-copilot-course-mcp-1    62MiB / 192MiB
crm-copilot-crm-api-1       73MiB / 256MiB
crm-copilot-crm-mcp-1       67MiB / 192MiB
crm-copilot-llm-gateway-1   105MiB / 256MiB
crm-copilot-postgres-1      36MiB / 256MiB
crm-copilot-prediction-1    288MiB / 512MiB
crm-copilot-proxy-1         44MiB / 64MiB
crm-copilot-qdrant-1        76MiB / 512MiB
crm-copilot-rag-1           374MiB / 768MiB
crm-copilot-web-1           56MiB / 192MiB
```

About 450 MB for core, 700 MB more for `ai` (most of it the embedding model in `rag`) and 900 MB
more for the chat. Every container has a `mem_limit`: one leaking service is killed and restarted
instead of taking your laptop with it.

### Step 8 — Tests, and clean up

```bash
make check
```

```text
23 passed · coverage 99%
✓ check complete
```

The tests need no Docker. `test_compose.py` reads `compose.yaml` and checks the promises of this
module: no secret written in it, only the proxy publishes a port, every image pinned or built here,
every service with a health check and a memory limit, jobs gate their services, crm-api does not
wait for its AI dependencies, the profiles, and only the gateway gets the key. The web app and the
MCP tools are tested against fakes, like module 11.

```bash
make down    # stop; the data stays in the volumes
make clean   # also delete the volumes: the next make up seeds, trains and indexes again
```

## Challenges

1. **`course_docs` in the UI.** Add a second knowledge-base box (or a scenario selector) on the
   customer page that asks the `course_docs` index.
2. **Back up the database.** `docker compose exec postgres pg_dump -U crm crm > backup.sql`.
   Delete the volume (`make clean`), bring the stack back, restore the backup, and check your
   tasks are still there.
3. **Hot reload in development.** Write a `compose.override.yaml` that mounts the web app's source
   into its container and runs uvicorn with `--reload`. Change a template and refresh the page.

## Done when…

- [ ] A fresh clone + `docker compose up` gives a working app
- [ ] Profiles let it run on 8 GB (core) and 16 GB (all)
- [ ] No secret is written in `compose.yaml`
- [ ] The chat app answers a CRM question through the MCP server, inside the stack

## Going further

- [Docker Compose docs](https://docs.docker.com/compose/) · [Startup order](https://docs.docker.com/compose/how-tos/startup-order/) · [Profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Qdrant](https://qdrant.tech/documentation/)
- [Caddy reverse proxy](https://caddyserver.com/docs/quick-starts/reverse-proxy)
- [Open WebUI](https://docs.openwebui.com/) · [LibreChat](https://www.librechat.ai/docs)
- **Choosing a UI.** `web` renders pages on the server (FastAPI and Jinja2): no build step, nothing to learn
  beyond HTML. [Streamlit](https://streamlit.io/) is the fastest way to a data app or a prototype, and a good way
  to learn. For a product, a [React](https://react.dev/) frontend scales better in design, state and performance,
  and with a coding agent it costs little more to build. AI Open Framework's UI is React.
