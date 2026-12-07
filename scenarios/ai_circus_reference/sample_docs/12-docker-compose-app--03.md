# 12 — A full app with Docker Compose - Concepts

Source: AI Open Training, module 12-docker-compose-app (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/README.md

### A Compose file in five words: services, networks, volumes, environment, secrets

[`compose.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/lab/compose.yaml) describes the whole system as data:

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

[`Dockerfile`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/lab/Dockerfile) is module 10's (pinned base, multi-stage, non-root, no uv in the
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
