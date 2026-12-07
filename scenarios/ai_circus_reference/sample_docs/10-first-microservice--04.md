# 10 — Your first microservice - Concepts

Source: AI Open Training, module 10-first-microservice (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/README.md

Loading data is not a request anyone waits for. It is a **job**: it runs, finishes and exits.
`crm-api seed` runs module 03's pipeline, keeps the latest snapshot of `customer_360` and swaps it
into the database in one transaction. It is **idempotent**: run it twice and you get the same
customers, and the tasks people created stay. It also drops the label `churned_next_6m`: a live
CRM cannot know the future.

### Reuse, don't copy

`crm-api` imports module 01's health score and module 03's pipeline as packages (path
dependencies in [`pyproject.toml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/lab/pyproject.toml)). The service is a thin HTTP shell around
them, as module 01 promised. The one piece of glue is in [`health.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/lab/src/crm_api/health.py):
the CRM has no logins, so "days since the last interaction" stands in for module 01's "days since
the last login". Mapping one model onto another is everyday work at a service boundary. Write the
mapping down where people will read it.

### Configuration and logs

- Every setting is a `CRM_API_*` environment variable, read by a typed `Settings` class like
  module 01's: host, port, database path, scenario folder, log format. The same image runs
  anywhere; only the environment changes. Even the database: set `CRM_API_DB_URL` to a
  `postgresql://…` URL and the same code uses Postgres instead of the SQLite file
  ([`db.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/lab/src/crm_api/db.py) hides the three differences). Module 12 does exactly that.
- Each request writes **one JSON line**: method, path, status, duration and a **request id**. The
  id comes from the caller's `X-Request-ID` header, or a new one is made, and it is sent back in
  the response. In module 11 one id follows a request across services; in module 14 a log
  collector reads these lines.

### A good Dockerfile

[`Dockerfile`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/lab/Dockerfile) follows the usual best practices:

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
