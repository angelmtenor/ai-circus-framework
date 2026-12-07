# 13 — A small data platform - Lab

Source: AI Open Training, module 13-data-platform (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/README.md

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
