# 13 — A small data platform - Concepts

Source: AI Open Training, module 13-data-platform (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/README.md

### Object storage: the lake

An S3 bucket is a flat list of **keys** (`runs/2026-07-02/gold/customer_360.parquet`) pointing
to immutable **objects**. There are no real folders and no in-place edits: you write a whole
object or nothing. That is why it scales, and why every cloud data platform is built on it.

[`lake.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/lab/src/crm_platform/lake.py) fixes four prefixes and one rule: **each run writes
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
[`gate.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/lab/src/crm_platform/gate.py) turns the counts into a decision:

| Check | Blocks the run when |
|---|---|
| all tables landed | one of the five files is missing |
| quarantine ≤ 1% | more than 1% of a table's rows broke their contract |
| customers shrink ≤ 5% | there are 5% fewer customers than in the last published run |

A blocked run keeps its silver, its quarantine and its report in the lake for whoever fixes the
source, logs an `ALERT` line, and publishes nothing: yesterday's data stays in place. Stale but
right beats fresh but wrong.

### Orchestration: scheduled, retried, observable

[`scheduler.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/lab/src/crm_platform/scheduler.py) is a loop that, every 15 seconds, runs the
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
