# 12 — A full app with Docker Compose - Lab

Source: AI Open Training, module 12-docker-compose-app (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/README.md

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
