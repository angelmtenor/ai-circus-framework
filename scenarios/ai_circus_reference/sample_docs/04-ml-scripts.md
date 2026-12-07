<!-- AI Open Training, module 04-ml-scripts (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/04-ml-scripts/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/04-ml-scripts.html -->

# 04 — Machine learning with scripts

> **Goal:** predict which Acme customers will churn in the next six months, explain each
> prediction, and prove the model is better than the simple rule from module 01.
>
> **Level 1 (AI with scripts) · Rung 1 (scripts) · ~3 h · Skills Map 1.6**

## Why this matters

Classic machine learning is still the workhorse of AI in business: churn, forecasting, risk,
maintenance. It is also where the core habits of AI engineering come from: start with a baseline,
validate honestly, look at the errors, explain the results. Module 08 reuses exactly these habits
to evaluate LLMs.

The CRM Copilot needs a churn risk for every customer, with reasons an account manager can act on.
A number without a reason gets ignored.

## Concepts

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/04-ml-scripts.svg" alt="Three training snapshots in 2025 and a test snapshot in 2026, each with a six-month label window; then baselines and LightGBM evaluated on the test snapshot and explained with SHAP" width="100%"></p>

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

A **SHAP value** says how much one feature pushed one customer's risk up or down, compared with an
average customer. For each customer the values add up exactly to the prediction. LightGBM computes
them itself, and the `shap` library draws two standard plots:

- **Beeswarm** (whole model): one dot per customer and feature. Position = push on risk, colour =
  feature value (red high, blue low).
- **Waterfall** (one customer): from the average risk to theirs, one feature at a time.

SHAP explains what the *model* uses. It does not prove what *causes* churn in the real world.

**A second opinion: permutation importance.** Shuffle one feature's column in the validation set
and measure how much the score drops. A big drop means the model leans on that feature. It works
with any model, and scikit-learn has it (`sklearn.inspection.permutation_importance`). Two
features that carry the same information share the credit, so each can look weak on its own.
When SHAP and permutation importance agree on the top features, you can trust that ranking more.

## Lab

```bash
cd ~/ai-open-training/modules/04-ml-scripts/lab
make setup
make data      # runs module 03's pipeline into ./data (bronze → silver → gold)
```

### Step 1 — Train and compare

```bash
make train
```

It takes about a minute (40 Optuna trials × 5 folds). Expected output:

```text
train: 2316 rows from 3 snapshots (14.4% churn) · test: 789 customers (14.4% churn) · k=79
Optuna: best cross-validated PR-AUC 0.587 after 40 trials
cross-validated PR-AUC on train: LightGBM (default) 0.528, LightGBM (tuned) 0.587
base rate                    PR-AUC 0.144  ROC-AUC 0.500  precision@79 0.11
rule (module 01)             PR-AUC 0.411  ROC-AUC 0.809  precision@79 0.43
LightGBM (default)           PR-AUC 0.560  ROC-AUC 0.866  precision@79 0.59
LightGBM (tuned)             PR-AUC 0.610  ROC-AUC 0.895  precision@79 0.65
LightGBM (default) on train  PR-AUC 1.000  ROC-AUC 1.000  precision@79 1.00
LightGBM (tuned) on train    PR-AUC 0.684  ROC-AUC 0.899  precision@79 0.95
```

Read it line by line:

- The tuned model calls 79 customers and **65% of them** were really about to leave. The rule
  gets 43%, a random list 11%.
- The default model scores **1.000 on its own training data**: it memorised it. Tuning closes
  part of the gap between training and test.
- The cross-validated score (0.587) predicted the test score (0.610) well. That is what makes
  cross-validation trustworthy.

Open `output/metrics.md` and `output/pr_curve.png`. In the calibration plot
(`output/calibration.png`), is a predicted 40% really 40%?

### Step 2 — Explain the model

Open `output/shap_beeswarm.png`.

![SHAP beeswarm: active_ratio_3m first, then yearly_renewal_in_6m and last_nps](https://github.com/angelmtenor/ai-open-training/blob/main/modules/04-ml-scripts/lab/docs/shap_beeswarm.png)

- **`active_ratio_3m`**: low usage (blue) pushes risk far up, high usage (red) down. The blue dots
  spread a lot: that is the adoption cliff, a threshold a straight line cannot draw.
- **`yearly_renewal_in_6m`**: yearly customers mostly leave at renewal. This feature is built in
  [`features.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/04-ml-scripts/lab/src/crm_churn/features.py) from business knowledge: feature engineering.
- **`last_nps`**: detractors (low scores, blue) push risk up.

Does this match the story in the [scenarios README](https://github.com/angelmtenor/ai-open-training/blob/main/scenarios/README.md)?

### Step 3 — Explain one customer

```bash
make predict ID=C0754
```

```text
C0754 Novabase Analytics · business · MRR €606
churn risk (6 months): 83% → HIGH (call list threshold 43%)
top reasons (SHAP, log-odds):
  ↑ active_ratio_3m = 0.33 (+1.86)
  ↑ last_nps = 6.00 (+0.59)
  ↑ features_used_3m = 7.00 (+0.56)
waterfall plot → output/why_C0754.png
```

![SHAP waterfall for C0754: from the average risk to 83%](https://github.com/angelmtenor/ai-open-training/blob/main/modules/04-ml-scripts/lab/docs/why_C0754.png)

This is what an account manager needs: *"Only a third of their seats are active, the last NPS
was a 6, and they use few features. Book an adoption session."* In module 05 an LLM turns these
reasons into that sentence.

### Step 4 — Leak the future on purpose

```bash
make train-leaky
```

```text
LightGBM (tuned)             PR-AUC 1.000  ROC-AUC 1.000  precision@79 1.00
```

A perfect score. The model found `has_cancellation_reason`, which only exists once a customer has
already left. **When a result looks too good to be true, look for leakage first.** The model card
of this run is marked LEAKY. Run `make train` again afterwards.

### Step 5 — Error analysis

```bash
make errors
```

```text
63 churners outside the top 79:
│ 80   ┆ C1056       ┆ Redpath Labs         ┆ enterprise ┆ 0.431345 ┆ 0.567562  │
│ 82   ┆ C0184       ┆ Greenpeak Energy     ┆ business   ┆ 0.421504 ┆ 0.550686  │
…
```

These are the customers the model missed. Pick five, run `make predict ID=…` for each, and look at
their notes in module 03 (`uv run crm-data sql "SELECT * FROM silver.interactions WHERE
customer_id = 'C1056'"`). Write down what they have in common. Missed churners usually leave
after a sudden event (an outage, a champion who quits) that no feature captures yet.

### Step 6 — The model card

Open `output/model_card.md`. It states what the model predicts, its intended use (and what it must
**not** be used for), the data, the metrics against the baseline, the main drivers and the known
limits. Every model that leaves your laptop needs one.

> **Security note.** The model is saved with `joblib` (`output/churn_model.joblib`). Loading a
> joblib or pickle file can run arbitrary code. Only load model files you created yourself, never
> one downloaded or received.

## Challenges

1. **A call budget.** Customer success can only make 40 calls this quarter. Change `top_k_share`
   (or `CHURN_TOP_K_SHARE`) and compare precision and recall. Which matters more for them?
2. **A new feature.** Add `outage_notes_90d` from interactions in module 03's gold SQL, then here.
   Does the cross-validated score improve? Do the missed churners from step 5 move up?
3. **A linear baseline.** Add a logistic regression (scikit-learn) as a third baseline. When is a
   simpler model good enough?
4. **More or fewer trials.** Run `uv run crm-churn train --trials 10` and `--trials 100`. Where
   does more tuning stop paying off?

## Done when…

- [ ] `make train` runs and the tuned model beats the rule on the test snapshot
- [ ] You can explain why the default model scores 1.000 on training data
- [ ] You explained one customer with `make predict` and read their waterfall plot
- [ ] You saw the leaky run and can explain why it is useless
- [ ] You wrote down what five missed churners have in common
- [ ] `make check` is green

## Going further

- [LightGBM parameter tuning guide](https://lightgbm.readthedocs.io/en/stable/Parameters-Tuning.html)
- [Optuna tutorial](https://optuna.readthedocs.io/en/stable/tutorial/index.html)
- [SHAP documentation](https://shap.readthedocs.io/) · [scikit-learn: permutation importance](https://scikit-learn.org/stable/modules/permutation_importance.html)
- [scikit-learn: learning curves](https://scikit-learn.org/stable/modules/learning_curve.html): would more data help, or a better model?
- [Interpretable Machine Learning (Molnar)](https://christophm.github.io/interpretable-ml-book/), and more explainability tools in the [ai-circus landscape](https://github.com/angelmtenor/ai-circus/blob/main/reference/landscape.md#explainability-in-depth)
- [Google's Rules of ML](https://developers.google.com/machine-learning/guides/rules-of-ml)
- [Model cards (Mitchell et al.)](https://arxiv.org/abs/1810.03993)
