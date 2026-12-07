<!-- AI Open Training, module 10-first-microservice (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/10-first-microservice.html -->

# 10 — Your first microservice

> **Goal:** wrap the CRM library in a real web service: typed contracts, tests, health checks and a
> hardened container image.
>
> **Level 2 (Services and architecture) · Rung 2 (local microservices) · ~3 h · Skills Map 2.1, 2.4**

## Why this matters

A script serves one person at one terminal. A **service** serves anyone who can send an HTTP
request: a web page, another service, an agent. Your logic stays the same; only the door changes.

[FastAPI](https://fastapi.tiangolo.com/) turns typed Python functions into that door. It checks
every request, writes the error answers and generates the documentation for you. The container
then packs the service with its exact runtime, so it behaves the same on your laptop, in CI and in
production.

This module builds `crm-api`, the first service of the design from
[module 09](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/README.md):

```text
domain   crm-api      customers, health score, tasks      ← this module
state    crm-db       one SQLite file now, Postgres in module 12; only crm-api touches it
job      seed         module 03's pipeline → the latest gold snapshot → crm-db
```

## Concepts

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/10-first-microservice.svg" alt="A request through crm-api: validation, a database dependency, the library function and the response model; the runtime's liveness and readiness probes, and the seed job loading crm-db" width="100%"></p>

### HTTP and REST in five minutes

A REST API is a set of **resources** (nouns, in the URL) and **methods** (verbs) to act on them:

| Request | Means | Success | Typical errors |
|---|---|---|---|
| `GET /customers` | List customers | `200` + a list | `422` bad query parameter |
| `GET /customers/C0754` | Read one customer | `200` + the customer | `404` no such customer, `422` malformed id |
| `POST /tasks` | Create a task | `201` + the new task | `404` unknown customer, `422` invalid body |

- **Status codes** tell the client what happened without reading the body: `2xx` it worked, `4xx`
  the client asked wrong, `5xx` the server failed. A `4xx` is worth fixing on the client side; a
  `5xx` may be worth a retry (module 11).
- **Idempotent** means doing it twice is the same as doing it once. `GET` is (it only reads). This
  lab's `POST /tasks` is not: send it twice and you get two tasks. Keep that in mind when a client
  retries.

### FastAPI: the function is the contract

```python
@app.get("/customers/{customer_id}/health", responses=NOT_FOUND)
def get_health(con: Db, customer_id: CustomerId) -> HealthScore:
    """The rule-based health score (module 01) and the inputs behind it."""
    return score_customer(load_customer(con, customer_id))
```

From that signature FastAPI knows a lot:

- `customer_id: CustomerId` is a path parameter that must match `^C\d{3,}$`. `/customers/novabase`
  never reaches your code: the client gets a `422` that says which field is wrong.
- `-> HealthScore` is the **response model**. FastAPI checks the output and drops any field the
  model does not declare, so you never leak a column by accident.
- `con: Db` is a **dependency**: FastAPI opens a database connection for each request, hands it to
  the function and closes it afterwards. Tests can point the app at their own database.
- The docstring becomes the endpoint's description in the docs at `/docs`.

The request and response models live in [`models.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/lab/src/crm_api/models.py). Together they
form the **OpenAPI** document at `/openapi.json`: a machine-readable contract that clients, code
generators and other teams rely on.

### A contract you can review

The lab commits that contract as [`openapi.json`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/lab/openapi.json). A test compares it with what
the code generates. If you rename a field, the test fails, and you must run `make openapi` and
commit the new file. The pull request then shows the contract change in plain sight: *"this breaks
the web app"* is caught in review, not in production.

### Liveness and readiness

A runtime (Docker, Kubernetes) asks a service two different questions:

| Probe | Question | `crm-api` answers | If it fails, the runtime… |
|---|---|---|---|
| `/healthz` (liveness) | Is the process alive? | Always `200`, without touching the database | restarts it |
| `/readyz` (readiness) | Can it serve requests now? | `200` if the database has customers, else `503` | stops sending it traffic |

Keep them apart. If liveness checked the database, a database outage would make the runtime
restart every healthy service in a loop, and fix nothing.

### Jobs and services

Loading data is not a request anyone waits for. It is a **job**: it runs, finishes and exits.
`crm-api seed` runs module 03's pipeline, keeps the latest snapshot of `customer_360` and swaps it
into the database in one transaction. It is **idempotent**: run it twice and you get the same
customers, and the tasks people created stay. It also drops the label `churned_next_6m`: a live
CRM cannot know the future.

### Reuse, don't copy

`crm-api` imports module 01's health score and module 03's pipeline as packages (path
dependencies in [`pyproject.toml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/lab/pyproject.toml)). The service is a thin HTTP shell around
them, as module 01 promised. The one piece of glue is in [`health.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/lab/src/crm_api/health.py):
the CRM has no logins, so "days since the last interaction" stands in for module 01's "days since
the last login". Mapping one model onto another is everyday work at a service boundary. Write the
mapping down where people will read it.

### Configuration and logs

- Every setting is a `CRM_API_*` environment variable, read by a typed `Settings` class like
  module 01's: host, port, database path, scenario folder, log format. The same image runs
  anywhere; only the environment changes. Even the database: set `CRM_API_DB_URL` to a
  `postgresql://…` URL and the same code uses Postgres instead of the SQLite file
  ([`db.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/lab/src/crm_api/db.py) hides the three differences). Module 12 does exactly that.
- Each request writes **one JSON line**: method, path, status, duration and a **request id**. The
  id comes from the caller's `X-Request-ID` header, or a new one is made, and it is sent back in
  the response. In module 11 one id follows a request across services; in module 14 a log
  collector reads these lines.

### A good Dockerfile

[`Dockerfile`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/lab/Dockerfile) follows the usual best practices:

| Practice | Why |
|---|---|
| **Pinned base**, by tag and digest | The same bytes every build. `latest` changes under your feet |
| **Multi-stage**: build with uv, copy only `.venv` | No uv, compilers or source tree in the final image: smaller, fewer things to attack |
| **Dependencies before code** | Editing your code rebuilds one small layer, not every package |
| **Non-root user** (`uid 10001`) | A bug in the service does not hand out root in the container |
| **State in a volume** (`/data`) | The container can be replaced at any time without losing data (ADR 0003) |
| **`HEALTHCHECK`** | `docker ps` shows `healthy`; Compose can wait for it (module 12) |
| **`.dockerignore`** | Never send `.venv`, outputs or `.env` files to the build |

The build context is the repo root, because the image also needs modules 01 and 03 and the
scenario data.

## Lab

```bash
cd ~/ai-open-training/modules/10-first-microservice/lab
make setup
```

No API key. Docker is needed only for step 7.

### Step 1 — Seed the database

```bash
make seed
```

```text
{"ts": "…", "level": "INFO", "logger": "crm_data.gold", "msg": "snapshot 2026-06-30: 789 customers, churn rate 14.4%"}
{"ts": "…", "level": "INFO", "logger": "crm_api.seed", "msg": "seeded 789 customers (as of 2026-06-30) into …/output/crm.db"}
```

Run it again. Same count: the job is idempotent. Read [`seed.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/lab/src/crm_api/seed.py) and
find the two places that make it so.

### Step 2 — Run it and read the docs

```bash
make run
```

Open <http://127.0.0.1:8100/docs>. Every endpoint is there, grouped as probes, customers and
tasks, with its parameters, models and error answers. Open `GET /customers/{customer_id}/health`,
click **Try it out**, enter `C0754` and **Execute**.

Leave the service running and open a second terminal for the next steps.

### Step 3 — Call it with curl and httpie

```bash
make smoke
```

```text
── GET /healthz
{"status":"ok"}
── GET /readyz
{"status":"ready","customers":789,"reason":null}
── GET /customers?limit=3
[{"customer_id":"C0001","name":"Brightforge Motors","plan":"enterprise",…}, …]
── GET /customers/C0754
{"customer_id":"C0754","name":"Novabase Analytics","plan":"business","seats":22,…}
── GET /customers/C0754/health
{"customer_id":"C0754","score":50,"risk":"medium","method":"rules","inputs":{"monthly_active_ratio":0.333,"support_tickets_90d":8,"days_since_last_contact":16,"nps":6}}
```

Now the errors. Predict each status code before you run it:

```bash
curl -i localhost:8100/customers/C9999
curl -i localhost:8100/customers/novabase
curl -i "localhost:8100/customers?limit=0"
```

```text
HTTP/1.1 404 Not Found              {"detail":"customer C9999 not found"}
HTTP/1.1 422 Unprocessable Content  {"detail":[{"type":"string_pattern_mismatch","loc":["path","customer_id"],…}]}
HTTP/1.1 422 Unprocessable Content  {"detail":[{"type":"greater_than_equal","loc":["query","limit"],…}]}
```

Create a task. [httpie](https://httpie.io/) is friendlier than curl for JSON; `uvx` runs it
without installing anything:

```bash
uvx --from httpie http POST :8100/tasks customer_id=C0754 title="Call to discuss the renewal" due_date=2026-07-15
uvx --from httpie http :8100/tasks customer_id==C0754
```

```text
HTTP/1.1 201 Created
{"customer_id": "C0754", "title": "Call to discuss the renewal", "due_date": "2026-07-15", "id": 1, "created_at": "…"}
```

Send the `POST` again, then list the tasks. Two tasks: `POST` is not idempotent. Try
`due_date=next-friday` too.

### Step 4 — Read the logs

Look at the terminal running the service. One JSON line per request:

```text
{"ts": "…", "level": "INFO", "logger": "crm_api.access", "msg": "GET /customers/C9999 404", "request_id": "ed8ea35a8b53", "method": "GET", "path": "/customers/C9999", "status": 404, "ms": 0.9}
```

Send your own request id and find it in the log:

```bash
curl -s -D - -o /dev/null -H "X-Request-ID: demo-42" localhost:8100/customers/C0754 | grep -i request-id
```

```text
x-request-id: demo-42
```

### Step 5 — Alive, but not ready

Stop the service (Ctrl+C) and start it on a database that does not exist:

```bash
CRM_API_DB_PATH=/tmp/empty.db make run
```

In the other terminal:

```bash
curl -i localhost:8100/healthz
curl -i localhost:8100/readyz
```

```text
HTTP/1.1 200 OK                    {"status":"ok"}
HTTP/1.1 503 Service Unavailable   {"status":"not ready","customers":0,"reason":"no customers — run the seed job"}
```

The process is alive, so nothing should restart it. It is not ready, so nothing should send it
traffic. Stop it and run `make run` again with the real database.

### Step 6 — Change the contract on purpose

In [`models.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/10-first-microservice/lab/src/crm_api/models.py), make task titles longer: in `TaskIn`, change
`max_length=200` to `max_length=500`. The code still works. Run:

```bash
make test
```

```text
FAILED tests/test_contract.py::test_openapi_matches_committed_contract
```

Only the contract test fails: what clients may send has changed, and someone should decide that
on purpose. A web form with a 200-character limit is now out of date. If the change is wanted,
`make openapi` updates the contract and `git diff openapi.json` shows exactly what changed for
clients. Here it is not wanted: undo it.

Now try a breaking change: rename `mrr_eur` to `mrr` in `CustomerSummary`. More tests fail, and
not only the contract one: the database column is still `mrr_eur`. Undo it too.

### Step 7 — The container

```bash
make docker-run
```

It builds the image, runs the seed job in a throwaway container that writes to the `crm-api-data`
volume, then starts the service on the same volume:

```text
{"ts": "…", "level": "INFO", "logger": "crm_api.seed", "msg": "seeded 789 customers (as of 2026-06-30) into /data/crm.db"}
✓ crm-api running on http://127.0.0.1:8100/docs — make docker-logs, make docker-stop
```

Check what you built (stop `make run` first if it still holds port 8100):

```bash
docker ps --filter name=crm-api --format '{{.Status}}'
docker exec crm-api id
docker images crm-api:dev --format '{{.Size}}'
make smoke
```

```text
Up 15 seconds (healthy)
uid=10001(app) gid=999(app) groups=999(app)
562MB
```

`healthy` comes from the `HEALTHCHECK`, and `uid=10001` shows it does not run as root.

The container has its own database, in the volume, not your local `output/crm.db`. Create a task
in it with the httpie command from step 3. Then throw the container away and start a new one:
`make docker-stop`, then `make docker-run`. List the tasks: yours is still there. It lives in the
volume, and the seed job keeps tasks.

Bonus: the image works with a **read-only** filesystem, because everything it writes goes to
`/data`:

```bash
make docker-stop
docker run --rm --read-only -v crm-api-data:/data -p 8100:8100 crm-api:dev
```

### Step 8 — Tests

```bash
make check
```

```text
20 passed, 1 skipped · coverage 96%
✓ check complete
```

The tests use FastAPI's `TestClient`: real HTTP requests against the app, in memory, no server. They
cover every endpoint, each `404` and `422`, readiness without data, the seed job (idempotent, keeps
tasks, never loads the label) and the contract. The one skipped test runs the same checks on Postgres when
`CRM_API_TEST_DB_URL` points at one; module 12 gives you that database.

## What comes next

Module 11 adds the services `crm-api` calls in the design: `prediction` (the LightGBM model from
module 04), `llm-gateway` and `rag`. Then `GET /customers/{id}/insight` joins them, with the
timeouts and fallbacks from [`architecture.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/architecture.yaml): if
`prediction` is down, the insight falls back to this module's health score.

## Challenges

1. **Pagination and filters.** Add `offset` and `plan` to `GET /customers`. Return the total in an
   `X-Total-Count` header. Update the contract and the tests.
2. **`POST /customers`.** Create a customer with validation: a unique id, a known plan, at least one
   seat. What should the answer be when the id already exists? (Hint: `409`.)
3. **Shrink the image.** 230 MB of the 562 MB are polars and DuckDB, which only the seed job uses.
   Build two targets from one Dockerfile, `seed` and `serve`, and measure the `serve` image.
   Compare with `docker history crm-api:dev`.
4. **Safe retries.** Accept an `Idempotency-Key` header on `POST /tasks`: the same key twice
   returns the first task instead of creating a second one. Why does a client that retries need
   this?

## Done when…

- [ ] `make check` and `make docker-run` both work
- [ ] The OpenAPI docs describe every endpoint, and you called each one from `/docs`, curl or httpie
- [ ] You can explain the difference between `404` and `422`, with an example of each
- [ ] You saw `/readyz` answer `503` while `/healthz` answered `200`, and can say why they differ
- [ ] You broke the contract test on purpose and know how a contract change gets reviewed
- [ ] The container runs as a non-root user and shows `healthy`

## Going further

- [FastAPI tutorial](https://fastapi.tiangolo.com/tutorial/) · [Testing in FastAPI](https://fastapi.tiangolo.com/tutorial/testing/)
- [HTTP status codes (MDN)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status)
- [Docker build best practices](https://docs.docker.com/build/building/best-practices/) · [uv in Docker](https://docs.astral.sh/uv/guides/integration/docker/)
- [Kubernetes liveness, readiness and startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- [OpenAPI specification](https://spec.openapis.org/oas/latest.html)
