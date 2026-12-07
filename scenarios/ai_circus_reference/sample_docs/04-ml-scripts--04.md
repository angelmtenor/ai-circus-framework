# 04 — Machine learning with scripts - Concepts

Source: AI Open Training, module 04-ml-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/04-ml-scripts/README.md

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
