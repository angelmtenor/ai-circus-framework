# 04 — Machine learning with scripts - Challenges

Source: AI Open Training, module 04-ml-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/04-ml-scripts/README.md

1. **A call budget.** Customer success can only make 40 calls this quarter. Change `top_k_share`
   (or `CHURN_TOP_K_SHARE`) and compare precision and recall. Which matters more for them?
2. **A new feature.** Add `outage_notes_90d` from interactions in module 03's gold SQL, then here.
   Does the cross-validated score improve? Do the missed churners from step 5 move up?
3. **A linear baseline.** Add a logistic regression (scikit-learn) as a third baseline. When is a
   simpler model good enough?
4. **More or fewer trials.** Run `uv run crm-churn train --trials 10` and `--trials 100`. Where
   does more tuning stop paying off?
