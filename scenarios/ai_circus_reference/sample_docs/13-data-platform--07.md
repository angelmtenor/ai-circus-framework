# 13 — A small data platform - Lab

Source: AI Open Training, module 13-data-platform (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/README.md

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
