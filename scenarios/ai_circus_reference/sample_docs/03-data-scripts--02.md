# 03 — Data with scripts - Why this matters

Source: AI Open Training, module 03-data-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/03-data-scripts/README.md

Every AI feature in this course reads the same customer data. If that data is wrong, every model,
prompt and dashboard built on it is wrong too, and usually nobody notices. Most real AI projects
spend more time here than anywhere else, and the projects that skip this step are the ones that
fail in production.

You will build the data foundation of the CRM Copilot: a small **bronze → silver → gold** pipeline
with data contracts, a quarantine for bad rows, a quality report, and a gold table that module 04
trains a model on.
