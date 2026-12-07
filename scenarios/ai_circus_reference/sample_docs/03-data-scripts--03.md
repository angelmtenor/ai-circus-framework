# 03 — Data with scripts - Concepts

Source: AI Open Training, module 03-data-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/03-data-scripts/README.md

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/03-data-scripts.svg" alt="Raw CSV to bronze, a contract splitting rows into silver and quarantine, then the gold customer_360 table; below, the five tables and their grain" width="100%"></p>

### The data you will use

Acme Cloud's CRM exports five files (synthetic, committed in
[`scenarios/acme_crm/data/raw/`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/scenarios/acme_crm/data/raw)). The
[scenarios README](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/scenarios/README.md) explains how they are generated.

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
[`contracts.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/03-data-scripts/lab/src/crm_data/contracts.py), for example:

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
