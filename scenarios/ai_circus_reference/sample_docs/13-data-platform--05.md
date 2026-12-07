# 13 — A small data platform - Lab

Source: AI Open Training, module 13-data-platform (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/README.md

```bash
cd ~/ai-open-training/modules/13-data-platform/lab
make setup
```

`make setup` creates this lab's `.env` (with a random secret for the lake) and runs module 12's
setup, because this stack **includes** module 12's [`compose.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/lab/compose.yaml):

```yaml
name: crm-copilot
include:
  - path: ../../12-docker-compose-app/lab/compose.yaml
    env_file: ../../12-docker-compose-app/lab/.env
```

One project, one network, the same volumes. Module 12's file is not copied or changed. It uses
about 1.1 GB more memory than module 12's core profile (measured below).

### Step 0 — Build and start

```bash
make build
make up
make ps
```

```text
✓ http://localhost:8080 · MLflow: http://mlflow.localhost:8080
SERVICE      STATE     STATUS
crm-api      running   Up 2 minutes (healthy)
mlflow       running   Up 2 minutes (healthy)
postgres     running   Up 2 minutes (healthy)
prediction   running   Up 2 minutes (healthy)
proxy        running   Up 2 minutes (healthy)
redpanda     running   Up 2 minutes (healthy)
scheduler    running   Up 2 minutes (healthy)
scorer       running   Up 2 minutes (healthy)
seaweedfs    running   Up 2 minutes (healthy)
seed         exited    Exited (0) 2 minutes ago
train        exited    Exited (0) 2 minutes ago
web          running   Up 2 minutes (healthy)
```

The scheduler and the scorer are loops, not web servers. Their health check reads a heartbeat
file that the loop touches every second: a stuck loop turns `unhealthy`.

### Step 1 — The first extract lands

The scenario's data ends on 2026-06-30, the quarter close. On 2026-07-01 the CRM drops its first
nightly full extract:

```bash
make land D=2026-07-01
make logs S=scheduler     # Ctrl-C to stop following
```

```text
… "logger": "crm_platform.source", "msg": "CRM export 2026-07-01: 5 tables → landing/2026-07-01/"
… "logger": "crm_data.ingest", "msg": "monthly_usage: 19097 in, 19097 valid"
… "logger": "crm_data.gold", "msg": "snapshot 2026-06-30: 789 customers, churn rate 14.4%"
… "logger": "crm_platform.pipeline", "msg": "run 2026-07-01 published: 1200 customers, 789 changed → 789 event(s)"
```

Within 15 seconds the scheduler saw the new date, ran module 03's pipeline on it, passed the gate
and published. Nothing was published before, so all 789 current customers are "changed": the
first run is a full load. The scorer works through the events in about 15 seconds:

```bash
make score C=C0754
```

```text
{
  "customer_id": "C0754",
  "as_of": "2026-06-30",
  "run": "2026-07-01",
  "churn_probability": 0.8003,
  "level": "high",
  "model_version": "96cfb998e5a6",
  "scored": "2026-12-03T18:22:06+00:00"
}
```

The same 0.8003 as in modules 11 and 12, now from the lake through the stream.

### Step 2 — Look inside the lake

```bash
make ls P=landing/
make ls P=runs/2026-07-01/
make cat K=published/current.json
make cat K=runs/2026-07-01/_run.json
```

```text
{
  "run": "2026-07-02",
  "code": "crm-platform 0.1.0",
  "inputs": [
    {"key": "landing/2026-07-02/customers.csv", "rows": 1200, "sha256": "10c0c4f0cbde…"},
    …
  ],
  "outputs": [… "runs/2026-07-02/gold/customer_360.parquet"],
  "checks": [{"name": "all tables landed", "ok": true, "detail": "5 of 5"}, …],
  "status": "published",
  "customers": 1200,
  "events": 12
}
```

(That is the record of day 2, from the next step: yours for day 1 lists 789 events.)

### Step 3 — The next day: only what changed

On 2026-07-02 late data arrives for the quarter: corrected June usage and late NPS answers, for
12 customers ([`source.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/lab/src/crm_platform/source.py) simulates it, the same way every
time).

```bash
make land D=2026-07-02
make status
```
