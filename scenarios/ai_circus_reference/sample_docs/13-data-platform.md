<!-- AI Open Training, module 13-data-platform (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/13-data-platform/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/13-data-platform.html -->

# 13 — A small data platform

> **Goal:** replace the module 03 scripts with a small but real data platform: object storage, scheduled jobs, contracts, quality gates and events.
>
> **Level 2 (Services and architecture) · Rung 3 (Docker Compose) · ~4 h · Skills Map 2.2, 1.5**

## Why this matters

Scripts on a laptop do not scale to a team or to daily data. A data platform makes data arrive on schedule, checks it before anyone uses it, keeps history, and tells you when something breaks. This is the lakehouse idea in miniature, with the same principles as large platforms.

In module 03 you ran the pipeline by hand, on files in a folder, once. In module 12 the `seed` and
`train` jobs still read the scenario's CSV files baked into the image. Real data does not work
like that: it arrives every night, sometimes late, sometimes broken, and several teams read it.
This module adds the four pieces that turn a pipeline into a platform, to the stack of module 12:

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/13-data-platform.svg" alt="The CRM extract lands in the SeaweedFS lake; the scheduler runs the pipeline, the quality gate publishes by moving a pointer or raises an alert, changes flow through Redpanda to the scorer, and retraining feeds the MLflow registry" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
           the CRM (simulated)
                 │ nightly full extract
                 ▼
   ┌──────────────────────────── seaweedfs (S3): the lake ───────────────────────────┐
   │ landing/<date>/*.csv ─▶ runs/<date>/silver, quarantine, gold, _run.json          │
   │                         published/current.json ──▶ the run everyone reads        │
   │                         serving/risk_scores/<customer>.json                      │
   └─────────────▲───────────────────────────────▲───────────────────────▲───────────┘
                 │ runs module 03's code          │ writes scores          │ reads gold
           [ scheduler ] ── customer.updated ──▶ [ scorer ] ──▶ [ prediction ]   [ retrain ] ──▶ (mlflow)
                 │         (redpanda: Kafka API)                                            registry
            quality gate
```

</details>

| Piece | Here | The same idea at scale |
|---|---|---|
| Object storage | [SeaweedFS](https://github.com/seaweedfs/seaweedfs), S3 API | Amazon S3, Azure Blob, Google Cloud Storage |
| Orchestration | a 60-line scheduler ([`scheduler.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/13-data-platform/lab/src/crm_platform/scheduler.py)) | Airflow, Dagster, Prefect |
| Events | [Redpanda](https://docs.redpanda.com/), Kafka API | Kafka, Confluent, Event Hubs, Kinesis |
| Model registry | [MLflow](https://mlflow.org/docs/latest/) | MLflow, the registries of cloud ML platforms |

The pipeline code is module 03's, unchanged: ingest, contracts, quarantine, gold. The training
code is module 04's. The new code, [`crm_platform`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/13-data-platform/lab/src/crm_platform), is the glue: about 500
lines.

## Concepts

### Object storage: the lake

An S3 bucket is a flat list of **keys** (`runs/2026-07-02/gold/customer_360.parquet`) pointing
to immutable **objects**. There are no real folders and no in-place edits: you write a whole
object or nothing. That is why it scales, and why every cloud data platform is built on it.

[`lake.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/13-data-platform/lab/src/crm_platform/lake.py) fixes four prefixes and one rule: **each run writes
only under its own `runs/<date>/`**.

| Prefix | Written by | Holds |
|---|---|---|
| `landing/<date>/` | the CRM | the extract, exactly as received (module 03's bronze) |
| `runs/<date>/` | one pipeline run | silver, quarantine, gold, the quality report, `_run.json` |
| `published/current.json` | the pipeline, last | a pointer: which run everyone should read |
| `serving/risk_scores/` | the scorer | the latest score of each customer |

**Compute and storage are separate.** A run downloads its inputs into a scratch folder, runs
module 03's code there, uploads what it made and deletes the folder. Any container, on any
machine, can run any date.

### Publishing is moving a pointer

Readers (the scorer, retraining, you) never read "the latest folder". They read
`published/current.json`, which names one run. Publishing a new day writes that run's files
first, under a new prefix nobody reads yet, and then overwrites the small pointer. Readers see the
old version or the new one, never half of each. A bad run is simply never pointed at; going back
is rewriting the pointer.

Table formats such as [Apache Iceberg](https://iceberg.apache.org/) and
[Delta Lake](https://delta.io/) are this idea, done properly: a metadata file points to the data
files of each table version, with schema evolution, time travel and concurrent writers on top.

### The quality gate

Module 03's contracts already split every row into valid (silver) and quarantined. A handful of
bad rows is normal: they wait in quarantine with their reason. A lot of them means the source is
broken, and publishing would feed wrong numbers to the model and to people.
[`gate.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/13-data-platform/lab/src/crm_platform/gate.py) turns the counts into a decision:

| Check | Blocks the run when |
|---|---|
| all tables landed | one of the five files is missing |
| quarantine ≤ 1% | more than 1% of a table's rows broke their contract |
| customers shrink ≤ 5% | there are 5% fewer customers than in the last published run |

A blocked run keeps its silver, its quarantine and its report in the lake for whoever fixes the
source, logs an `ALERT` line, and publishes nothing: yesterday's data stays in place. Stale but
right beats fresh but wrong.

### Orchestration: scheduled, retried, observable

[`scheduler.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/13-data-platform/lab/src/crm_platform/scheduler.py) is a loop that, every 15 seconds, runs the
pipeline for each landed date that has no run record yet. It is a **sensor**: it reacts to data
arriving rather than to the clock. A cron job at 02:00 would run whether or not the extract
came. Three rules make it safe, and they are the same in Airflow or Dagster:

- **Idempotent.** A date with a run record is done. Running the loop twice changes nothing; a
  crash halfway leaves no record, so the date is simply run again.
- **Retried, but only when it can help.** The lake or the stream being down is retried with
  back-off (2 s, 4 s…). A blocked gate is not retried: the data is wrong, and only a new export
  fixes it.
- **Observable.** Every run ends in one log line; every failure in an `ALERT` line that module 14
  will turn into a notification.

### Events: only what changed

After building gold, the pipeline compares each customer's features with the last published run
and sends a `customer.updated` event for each one that changed. The key is the customer id, so
all events of one customer stay in order. The value carries the features (never the label: it is
only known later, and a model must not see it).

[`scorer.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/13-data-platform/lab/src/crm_platform/scorer.py) consumes them as the consumer group `scorer`: it
asks the prediction service for that one customer and stores the score. Two guarantees make this
robust, and both are worth remembering:

- **At least once.** The scorer commits its position in the stream only after the score is
  stored. If it crashes in between, it reads the event again. Scoring twice is harmless, because
  it overwrites the same document. That makes the operation **idempotent**.
- **The stream is a buffer.** If prediction is down, the scorer waits and retries. The events
  wait in Redpanda (you will see the **lag** grow), and nothing is lost.

The pipeline itself sends events *before* it moves the pointer. If sending fails, the run is
retried and the events are sent again: at least once, end to end.

### Batch or streaming?

| | Nightly batch: score all 789 | Events: score what changed |
|---|---|---|
| Freshness | up to a day | seconds after the data lands |
| Work per day | 789 predictions | 12 on a normal day here |
| Moving parts | a job | a broker, a consumer, offsets, lag |
| Good for | reports, training, anything that needs a full, consistent snapshot | alerts, user-facing scores, anything someone acts on now |

Most platforms use both. Here the first run of all is a full load (789 events), and every day
after that is incremental.

### Lineage and the registry

Every run writes `runs/<date>/_run.json`: the input keys with their row counts and SHA-256
checksums, the outputs, each check of the gate, the code version and the outcome. That record
answers "where did this number come from?" months later.

Retraining reads the **published** gold only, so every model learns from data that passed the
gate. The MLflow run records which lake run it came from (`data.run`), and the **registry** keeps
every version of `churn-model`. A new version takes the `champion` alias only if it is at least as
good as the current champion. Otherwise it stays registered as a challenger. Serving the champion
is the next step: a challenge here, a pipeline in module 15.

## Lab

```bash
cd ~/ai-open-training/modules/13-data-platform/lab
make setup
```

`make setup` creates this lab's `.env` (with a random secret for the lake) and runs module 12's
setup, because this stack **includes** module 12's [`compose.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/12-docker-compose-app/lab/compose.yaml):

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
12 customers ([`source.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/13-data-platform/lab/src/crm_platform/source.py) simulates it, the same way every
time).

```bash
make land D=2026-07-02
make status
```

```text
{
  "landed": ["2026-07-01", "2026-07-02"],
  "runs": {
    "2026-07-01": "published, 789 event(s)",
    "2026-07-02": "published, 12 event(s)"
  },
  "published": {"run": "2026-07-02", "gold": "runs/2026-07-02/gold/customer_360.parquet", "customers": 1200, …},
  "scores": 789
}
```

The run rebuilt gold in full (it is small) but sent 12 events, not 789. The scorer re-scored those
12 and nobody else:

```bash
docker compose logs scorer | grep 'C0116'
```

```text
scorer-1  | {… "msg": "scored C0116: medium (0.26) from run 2026-07-01"}
scorer-1  | {… "msg": "scored C0116: medium (0.36) from run 2026-07-02"}
```

C0116's late data (fewer active users, more tickets, an NPS of 2–6) raised its risk from 26% to
36%, seconds after the data landed. There was no nightly batch over all customers.

### Step 4 — A bad batch

On 2026-07-03 the CRM's usage export has a bug: June's active users are replaced by the number of
sessions.

```bash
make land D=2026-07-03 BAD=1
make logs S=scheduler
```

```text
… "level": "WARNING", … "msg": "monthly_usage: 816 row(s) quarantined → /data/work/2026-07-03/lake/quarantine/monthly_usage.csv"
… "level": "ERROR", … "msg": "ALERT run 2026-07-03 blocked by the quality gate: monthly_usage: quarantine ≤ 1% (816 of 19097 rows (4.3%))"
… "level": "ERROR", … "msg": "ALERT nothing published; gold still points to run 2026-07-02"
```

The contracts caught every broken row, and the gate stopped the batch before gold. No events
were sent and no scores changed. `make status` shows `"2026-07-03": "blocked"`, still publishing
2026-07-02. The evidence stays in the lake:

```bash
make cat K=runs/2026-07-03/quarantine/monthly_usage.csv | head -3
```

```text
customer_id,month,seats,active_users,sessions,api_calls,features_used,tickets_opened,_error
C0001,2026-06-01,615,5180,5180,17420,8,4,"row: Value error, active_users cannot exceed seats"
C0002,2026-06-01,7,71,71,0,12,2,"row: Value error, active_users cannot exceed seats"
```

The scheduler will not retry it: retrying cannot fix data. The CRM team fixes its export and
sends it again, and you re-run that date by hand:

```bash
make land D=2026-07-03
make run D=2026-07-03
```

```text
… "msg": "run 2026-07-03 published: 1200 customers, 12 changed → 12 event(s)"
```

### Step 5 — The stream as a buffer

Stop the model service and land another day:

```bash
docker compose stop prediction
make land D=2026-07-04
docker compose exec redpanda rpk group describe scorer
```

```text
GROUP                  scorer
STATE                  Stable
TOTAL-LAG              12

TOPIC                 PARTITION  CURRENT-OFFSET  LOG-START-OFFSET  LOG-END-OFFSET  LAG
crm.customer.updated  0          813             0                 825             12
```

The pipeline published and sent 12 events. The scorer cannot score them: it logs
`prediction unavailable (prediction: connection refused): retrying C0019 in 5s` and does not
commit. **Lag** is the number of events written but not yet processed, and the most watched
number on any streaming system. Bring prediction back:

```bash
docker compose start prediction
docker compose exec redpanda rpk group describe scorer | grep LAG
```

```text
TOTAL-LAG              0
```

All 12 were scored. Nothing was lost, and nobody re-ran anything.

### Step 6 — Retrain from the lake

```bash
make retrain
```

```text
… crm_churn.train: LightGBM (tuned)             PR-AUC 0.598  ROC-AUC 0.891  precision@79 0.62
🏃 View run retrain on 2026-07-04 at: http://mlflow:5000/#/experiments/1/runs/…
… churn-model version 1: PR-AUC 0.598 (champion none) → promoted to champion
{
  "version": "1",
  "pr_auc": 0.598,
  "champion_before": null,
  "promoted": true,
  "data_run": "2026-07-04"
}
```

Module 04's training ran on the published gold, so the late data is in it: PR-AUC 0.598 against
0.609 on the original data of modules 04–12. Open
<http://mlflow.localhost:8080>: the experiment `churn` has the run with its parameters, its metrics
and the model bundle, tagged with the lake run it learned from. **Models** shows `churn-model`
version 1 with the alias `champion`.

Run `make retrain` again. Version 2 has the same data and the same seed, so it ties and takes the
alias (a tie is promoted). A worse version stays registered without the alias: when we retrained
after day 3 (PR-AUC 0.603) and again after day 4, the log said
`churn-model version 2: PR-AUC 0.598 (champion 0.603) → kept as a challenger`.

### Step 7 — What it costs

```bash
make stats
```

```text
NAME                       MEM USAGE / LIMIT
crm-copilot-mlflow-1       210MiB / 768MiB
crm-copilot-redpanda-1     179MiB / 512MiB
crm-copilot-scheduler-1    274MiB / 1GiB
crm-copilot-scorer-1       88MiB / 256MiB
crm-copilot-seaweedfs-1    327MiB / 512MiB
…
```

About 1.1 GB on top of module 12's core, plus up to 1.5 GB while a `make retrain` runs.

> **MLflow's job workers.** Out of the box, the MLflow server starts about ten background worker
> processes for features this lab does not use, and takes about 1.8 GB. `compose.yaml` turns them
> off (`MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false`). Always measure what an image really costs
> before you put it on a small machine.

### Step 8 — Tests, and clean up

```bash
make check
```

```text
27 passed · coverage 93%
✓ check complete
```

The tests need no Docker. The lake is [moto](https://github.com/getmoto/moto), an in-memory S3;
the stream, the model service and the Kafka client are fakes; MLflow writes to a temporary folder.
They run the real pipeline on the real scenario: the first run sends 789 events, the next day only
the 12 changed customers, the bad batch is blocked with the pointer untouched, the scheduler is
idempotent and retries, the scorer waits for prediction, and a worse model is registered but not
promoted.

```bash
make down    # stop; the lake, the stream and the registry stay in their volumes
make clean   # also delete every volume, module 12's included
```

## Challenges

1. **Backfill a month, idempotently.** Land and run 2026-07-05 to 2026-07-31 with a loop. Then
   run the whole loop again: nothing must change (same pointer, no new events). Which property of
   the scheduler makes that true?
2. **A data catalog page.** Generate `catalog.md` from module 03's contracts
   ([`contracts.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/03-data-scripts/lab/src/crm_data/contracts.py)): every table, its columns,
   types and rules, and the last published run with its row counts.
3. **Batch vs events, measured.** Write a `score-all` command that scores every customer of the
   published gold. Compare it with the scorer over a week of landed days: predictions made, time
   taken, and how stale a score can be.
4. **Serve the champion.** Make the `train` job of module 12 (or a new `deploy-model` command)
   download the `champion` version from MLflow into the `models` volume instead of training.
   Restart `prediction` and check the `model_version` it reports.

## Done when…

- [ ] Data lands, is validated, transformed and published on a schedule
- [ ] A bad batch is stopped before gold
- [ ] Events update scores without a full rebuild

## Going further

- [SeaweedFS](https://github.com/seaweedfs/seaweedfs) · [Amazon S3 concepts](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html)
- [Apache Iceberg](https://iceberg.apache.org/) · [Delta Lake](https://delta.io/): the pointer idea, done properly
- [Redpanda](https://docs.redpanda.com/) · [Kafka consumer groups and offsets](https://kafka.apache.org/documentation/#intro_consumers)
- [MLflow Model Registry](https://mlflow.org/docs/latest/ml/model-registry/)
- [Dagster](https://docs.dagster.io/) · [Airflow](https://airflow.apache.org/docs/): orchestrators, when a loop is no longer enough
