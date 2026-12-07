# 10 — Your first microservice - Lab

Source: AI Open Training, module 10-first-microservice (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/README.md

In [`models.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/lab/src/crm_api/models.py), make task titles longer: in `TaskIn`, change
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
