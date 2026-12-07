# 10 — Your first microservice - Lab

Source: AI Open Training, module 10-first-microservice (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/README.md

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

Run it again. Same count: the job is idempotent. Read [`seed.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/lab/src/crm_api/seed.py) and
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
