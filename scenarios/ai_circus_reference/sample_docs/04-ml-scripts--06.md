# 04 — Machine learning with scripts - Lab

Source: AI Open Training, module 04-ml-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/04-ml-scripts/README.md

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
