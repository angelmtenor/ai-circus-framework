# 13 — A small data platform - Why this matters

Source: AI Open Training, module 13-data-platform (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/README.md

Scripts on a laptop do not scale to a team or to daily data. A data platform makes data arrive on schedule, checks it before anyone uses it, keeps history, and tells you when something breaks. This is the lakehouse idea in miniature, with the same principles as large platforms.

In module 03 you ran the pipeline by hand, on files in a folder, once. In module 12 the `seed` and
`train` jobs still read the scenario's CSV files baked into the image. Real data does not work
like that: it arrives every night, sometimes late, sometimes broken, and several teams read it.
This module adds the four pieces that turn a pipeline into a platform, to the stack of module 12:

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/13-data-platform.svg" alt="The CRM extract lands in the SeaweedFS lake; the scheduler runs the pipeline, the quality gate publishes by moving a pointer or raises an alert, changes flow through Redpanda to the scorer, and retraining feeds the MLflow registry" width="100%"></p>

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
| Orchestration | a 60-line scheduler ([`scheduler.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/lab/src/crm_platform/scheduler.py)) | Airflow, Dagster, Prefect |
| Events | [Redpanda](https://docs.redpanda.com/), Kafka API | Kafka, Confluent, Event Hubs, Kinesis |
| Model registry | [MLflow](https://mlflow.org/docs/latest/) | MLflow, the registries of cloud ML platforms |

The pipeline code is module 03's, unchanged: ingest, contracts, quarantine, gold. The training
code is module 04's. The new code, [`crm_platform`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/lab/src/crm_platform), is the glue: about 500
lines.
