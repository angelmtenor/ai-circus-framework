# 10 — Your first microservice - Concepts

Source: AI Open Training, module 10-first-microservice (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/README.md

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/10-first-microservice.svg" alt="A request through crm-api: validation, a database dependency, the library function and the response model; the runtime's liveness and readiness probes, and the seed job loading crm-db" width="100%"></p>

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

The request and response models live in [`models.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/lab/src/crm_api/models.py). Together they
form the **OpenAPI** document at `/openapi.json`: a machine-readable contract that clients, code
generators and other teams rely on.

### A contract you can review

The lab commits that contract as [`openapi.json`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/lab/openapi.json). A test compares it with what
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
