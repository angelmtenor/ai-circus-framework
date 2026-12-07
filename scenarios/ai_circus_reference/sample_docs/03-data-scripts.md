<!-- AI Open Training, module 03-data-scripts (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/03-data-scripts/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/03-data-scripts.html -->

# 03 — Data with scripts

> **Goal:** turn raw CRM exports into clean, validated, analysis-ready tables, using only scripts,
> files and SQL, with no servers.
>
> **Level 1 (AI with scripts) · Rung 1 (scripts) · ~3 h · Skills Map 2.2**

## Why this matters

Every AI feature in this course reads the same customer data. If that data is wrong, every model,
prompt and dashboard built on it is wrong too, and usually nobody notices. Most real AI projects
spend more time here than anywhere else, and the projects that skip this step are the ones that
fail in production.

You will build the data foundation of the CRM Copilot: a small **bronze → silver → gold** pipeline
with data contracts, a quarantine for bad rows, a quality report, and a gold table that module 04
trains a model on.

## Concepts

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/03-data-scripts.svg" alt="Raw CSV to bronze, a contract splitting rows into silver and quarantine, then the gold customer_360 table; below, the five tables and their grain" width="100%"></p>

### The data you will use

Acme Cloud's CRM exports five files (synthetic, committed in
[`scenarios/acme_crm/data/raw/`](https://github.com/angelmtenor/ai-open-training/blob/main/scenarios/acme_crm/data/raw)). The
[scenarios README](https://github.com/angelmtenor/ai-open-training/blob/main/scenarios/README.md) explains how they are generated.

```text
customers ──1:1── subscriptions          who they are · what they pay (plan, seats, MRR, status)
    │
    ├──1:N── monthly_usage                per month: seats, active users, sessions, tickets…
    ├──1:N── interactions                 notes from emails, calls, tickets, meetings
    └──1:N── nps_responses                survey answers (0–10)
```

**Grain** is the first thing to know about any table: what one row means. `monthly_usage` has one
row per customer *and month*. Mixing grains is the most common source of wrong numbers, for
example averaging a monthly metric over a table with one row per note.

### Bronze, silver, gold

| Layer | What it holds | Rule |
|---|---|---|
| **bronze** | Files exactly as received, plus a manifest (rows, checksum) | Never modified. You can always replay from here |
| **silver** | Validated, typed rows, one Parquet file per table | Only rows that pass the **contract**. Same grain as the source |
| **quarantine** | Rows that failed, with the reason | Visible and fixable, never silently dropped |
| **gold** | Business-ready tables, such as `customer_360` | Built with SQL from silver. Documented grain |

### Data contracts

A contract states what a valid row looks like: types, allowed values, ranges, and rules across
columns. Here every table has a Pydantic model in
[`contracts.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/03-data-scripts/lab/src/crm_data/contracts.py), for example:

```python
class MonthlyUsage(Row):
    customer_id: str = Field(pattern=r"^C\d{4}$")
    month: date  # must be the 1st of a month (validator below)
    seats: int = Field(ge=1)
    active_users: int = Field(ge=0)  # and never more than seats (validator below)
    ...
```

When a supplier sends a broken file, the contract catches it at the door.

### CSV vs Parquet

The raw exports are CSV because that is how data usually arrives. From silver on, everything is
**Parquet**:

| | CSV | Parquet |
|---|---|---|
| Types | None: everything is text until parsed | Stored with the data (dates are dates) |
| Size | Large | Compressed, often 5–20× smaller |
| Reading one column | Reads the whole file | Reads only that column (columnar) |
| Human-readable | Yes | No: use a tool such as DuckDB |

### Time and leakage

`customer_360` describes each customer **as of a snapshot date**. Features use only data on or
before that date, and the label (`churned_next_6m`) looks at the six months *after* it. Four
snapshots are built: three in 2025 (for training) and 2026-06-30 (for testing). The same customer
appears once per snapshot, so the grain of `customer_360` is *customer × snapshot*. Getting this wrong is
called **leakage**. The model looks great offline and fails in real life, because it was trained on
information from the future. A test in the lab proves the gold SQL ignores future months.

## Lab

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

Open [`scenarios/acme_crm/scenario.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/scenarios/acme_crm/scenario.yaml). It declares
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

Open [`gold.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/03-data-scripts/lab/src/crm_data/gold.py). It is one SQL query with four CTEs: `alive`, `usage`,
`nps` and `notes`. Find where each feature is computed and check that **every** filter uses
`<= $s`. Then read `test_gold_features_only_use_the_past` in
[`tests/test_pipeline.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/03-data-scripts/lab/tests/test_pipeline.py). It builds a tiny dataset where January
(after the snapshot) would change the answer, and asserts that it does not.

### Step 6 — CSV vs Parquet, measured

```bash
uv run python - <<'EOF'
import os, time, polars as pl
for f in ("../../../scenarios/acme_crm/data/raw/interactions.csv", "output/silver/interactions.parquet"):
    t = time.perf_counter()
    df = pl.read_csv(f) if f.endswith(".csv") else pl.read_parquet(f)
    ms = (time.perf_counter() - t) * 1000
    print(f"{os.path.basename(f):22} {os.path.getsize(f) / 1024:6.0f} KB {ms:6.1f} ms  date type: {df['date'].dtype}")
EOF
```

Typical result: the Parquet file is about 20× smaller, faster to read, and its `date` column is a
real `Date` instead of text.

## Challenges

1. **A new contract rule.** `discount_pct` must be 0 on the Starter plan unless the customer is in
   Education. Add it, write a test that fails first, and see whether any real rows break it.
2. **A new gold feature.** Add `seats_growth_6m` (seats now vs six months before the snapshot).
   Prove it does not leak with a test like the existing one.
3. **Incremental ingestion.** Skip inbox files whose checksum is already in the manifest.
4. **A second gold table.** `monthly_kpis`: one row per month with active customers, MRR, new and
   churned customers. Check the grain twice.

## Done when…

- [ ] `make data` rebuilds bronze → silver → gold from scratch and writes the quality report
- [ ] You fed the bad batch and found each quarantined row's reason
- [ ] You answered the three SQL questions in step 4
- [ ] You can explain the grain of `customer_360` and why every feature uses only data up to the snapshot
- [ ] `make check` is green, including one new test of your own

## Going further

- [DuckDB documentation](https://duckdb.org/docs/) · [Polars user guide](https://docs.pola.rs/)
- [Pydantic validators](https://docs.pydantic.dev/latest/concepts/validators/)
- Medallion architecture (bronze/silver/gold): the pattern behind module 13's data platform
