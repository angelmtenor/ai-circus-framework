# 04 — Machine learning with scripts - Lab

Source: AI Open Training, module 04-ml-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/04-ml-scripts/README.md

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

![SHAP beeswarm: active_ratio_3m first, then yearly_renewal_in_6m and last_nps](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/04-ml-scripts/lab/docs/shap_beeswarm.png)

- **`active_ratio_3m`**: low usage (blue) pushes risk far up, high usage (red) down. The blue dots
  spread a lot: that is the adoption cliff, a threshold a straight line cannot draw.
- **`yearly_renewal_in_6m`**: yearly customers mostly leave at renewal. This feature is built in
  [`features.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/04-ml-scripts/lab/src/crm_churn/features.py) from business knowledge: feature engineering.
- **`last_nps`**: detractors (low scores, blue) push risk up.

Does this match the story in the [scenarios README](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/scenarios/README.md)?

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

![SHAP waterfall for C0754: from the average risk to 83%](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/04-ml-scripts/lab/docs/why_C0754.png)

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
