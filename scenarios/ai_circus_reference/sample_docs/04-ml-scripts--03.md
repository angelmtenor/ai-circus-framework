# 04 — Machine learning with scripts - Concepts

Source: AI Open Training, module 04-ml-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/04-ml-scripts/README.md

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/04-ml-scripts.svg" alt="Three training snapshots in 2025 and a test snapshot in 2026, each with a six-month label window; then baselines and LightGBM evaluated on the test snapshot and explained with SHAP" width="100%"></p>

### Framing the problem

Before any code, write down four things:

| Question | Answer for Acme |
|---|---|
| **What do we predict?** | Will this customer cancel in the next 6 months? (yes/no) |
| **When do we predict?** | On a snapshot date, with data up to that day only |
| **What will people do with it?** | Customer success calls the 10% riskiest customers |
| **How do we know it works?** | Of the customers we call, how many really were about to leave? |

The last answer chooses the metric. The third one sets `k`, the size of the call list.

### Leakage: data from the future

The gold table from module 03 only uses data up to each snapshot. But the raw `subscriptions`
table has a column `cancellation_reason`. It is only filled in *after* a customer leaves. A model
that sees it gets a perfect score offline and is useless in real life. You will try this on
purpose in step 4.

### Split by time

The model trains on the past and is tested on a later period, as it will be used:

```text
2025-06-30 ─┐
2025-09-30 ─┼─ training: 3 snapshots stacked (~2,300 rows)       label = churn in the next 6 months
2025-12-31 ─┘
2026-06-30 ─── test: 789 customers, never seen during training    label = churn in 2026-07..12
```

A random split would mix the same customers and months into both sides and flatter the model.

### Baselines first

A model only earns its complexity if it beats something simpler:

1. **Base rate.** Everyone gets the average churn rate. It ranks nobody, so it is the floor.
2. **The rule.** The health score from module 01 (usage, tickets, NPS with fixed weights). It is
   transparent and costs nothing. This is the one to beat.

### LightGBM and tuning

**LightGBM** (Light Gradient Boosting Machine) builds hundreds of small decision trees, each one
correcting the errors of the previous ones. It is fast, handles missing values, and finds
thresholds ("below 45% active users, risk jumps") and interactions ("tickets only matter when
NPS is low") without you writing them down.

With its **default parameters** it memorises small datasets: it scores perfectly on the training
data and much worse on new data. That is **overfitting**. Its parameters (tree size, learning
rate, minimum rows per leaf, penalties…) must fit the data.

**Optuna** finds them. Each *trial* proposes a set of parameters and scores it with **5-fold
cross-validation** on the training data. The training rows are split into 5 parts, the model
trains on 4 and is scored on the fifth, five times over. Optuna learns from earlier trials which
regions look promising. The test snapshot is never used for tuning.

Folds are **grouped by customer**. With stacked snapshots, the same customer appears three times,
and they must never be in the training part and the scoring part of a fold at once.

### Metrics that match the decision

Churners are rare (about 14%), so accuracy is misleading: predicting "nobody churns" is 86% accurate.

| Metric | Question it answers | Random guess |
|---|---|---|
| **precision@k** | Of the k customers we call, how many really were about to leave? | 14% |
| **recall@k** | Of all the customers who left, how many were on our call list? | 10% |
| **PR-AUC** | How good is the ranking overall, focused on the churners? | 0.14 (the churn rate) |
| **ROC-AUC** | Chance a random churner ranks above a random stayer | 0.50 |
| **Brier score** | Are the probabilities themselves right? (lower is better) | — |

### SHAP: why this customer?
