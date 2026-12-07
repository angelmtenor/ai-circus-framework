# 03 — Data with scripts - Lab

Source: AI Open Training, module 03-data-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/03-data-scripts/README.md

```bash
cd ~/ai-open-training/modules/03-data-scripts/lab
make setup
```

### Step 1 — Look at the raw data first

Always look before you transform:

```bash
head -3 ../../../scenarios/acme_crm/data/raw/subscriptions.csv
wc -l ../../../scenarios/acme_crm/data/raw/*.csv
```

Open [`scenarios/acme_crm/scenario.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/scenarios/acme_crm/scenario.yaml). It declares
each table's file, key and grain. The pipeline reads this file instead of hard-coding paths, which
is what lets the same code serve another scenario later.

### Step 2 — Run the pipeline

```bash
make data
```

Expected output:

```text
INFO    customers: 1200 in, 1200 valid
INFO    subscriptions: 1200 in, 1200 valid
INFO    monthly_usage: 19097 in, 19097 valid
INFO    interactions: 7638 in, 7638 valid
INFO    nps_responses: 3522 in, 3522 valid
INFO    snapshot 2025-06-30: 764 customers, churn rate 12.8%
INFO    snapshot 2025-09-30: 770 customers, churn rate 14.3%
INFO    snapshot 2025-12-31: 782 customers, churn rate 16.1%
INFO    snapshot 2026-06-30: 789 customers, churn rate 14.4%
```

Look at what it produced:

```bash
tree output -L 2
cat output/bronze/_manifest.json | head -12
```

Then open `output/quality_report.md`: row counts, types, nulls and ranges for every table.
**Read the nulls column of gold.** Why do some customers have no `last_nps`? Is that a bug or a
fact?

### Step 3 — A bad batch arrives

A new monthly usage file lands, and it has problems. Drop it in the inbox and re-run:

```bash
mkdir -p inbox && cp inbox_samples/monthly_usage__2027-01.csv inbox/
make data
cat output/quarantine/monthly_usage.csv
```

Five rows are quarantined, each with its reason (unknown customer id, a month 13, more active
users than seats, negative sessions…). The two good rows went through, and the pipeline still
finished. Compare that with a script that crashes on the first bad row, or worse, one that loads
everything.

Remove the inbox afterwards: `rm -rf inbox && make data`.

### Step 4 — Query with SQL, no database server

DuckDB runs SQL directly on Parquet files:

```bash
make sql
```

```text
┌────────────┬───────────┬────────────┐
│    plan    │ customers │ churn_rate │
├────────────┼───────────┼────────────┤
│ starter    │       299 │      0.194 │
│ enterprise │       151 │      0.119 │
│ business   │       339 │      0.112 │
└────────────┴───────────┴────────────┘
```

Now write your own queries with `uv run crm-data sql "…"`. Try these:

1. Average `active_ratio_3m` for churned vs retained customers at the 2025-12-31 snapshot.
2. The 10 customers with the most `problem_notes_90d` at the latest snapshot, with their plan and MRR.
3. Monthly active users across all customers over 2025–2026 (from `silver.monthly_usage`).

Does the data match the story told in the scenarios README?

### Step 5 — Read the gold SQL

Open [`gold.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/03-data-scripts/lab/src/crm_data/gold.py). It is one SQL query with four CTEs: `alive`, `usage`,
`nps` and `notes`. Find where each feature is computed and check that **every** filter uses
`<= $s`. Then read `test_gold_features_only_use_the_past` in
[`tests/test_pipeline.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/03-data-scripts/lab/tests/test_pipeline.py). It builds a tiny dataset where January
(after the snapshot) would change the answer, and asserts that it does not.

### Step 6 — CSV vs Parquet, measured
