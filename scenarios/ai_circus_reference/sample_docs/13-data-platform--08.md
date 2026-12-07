# 13 — A small data platform - Challenges

Source: AI Open Training, module 13-data-platform (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/README.md

1. **Backfill a month, idempotently.** Land and run 2026-07-05 to 2026-07-31 with a loop. Then
   run the whole loop again: nothing must change (same pointer, no new events). Which property of
   the scheduler makes that true?
2. **A data catalog page.** Generate `catalog.md` from module 03's contracts
   ([`contracts.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/03-data-scripts/lab/src/crm_data/contracts.py)): every table, its columns,
   types and rules, and the last published run with its row counts.
3. **Batch vs events, measured.** Write a `score-all` command that scores every customer of the
   published gold. Compare it with the scorer over a week of landed days: predictions made, time
   taken, and how stale a score can be.
4. **Serve the champion.** Make the `train` job of module 12 (or a new `deploy-model` command)
   download the `champion` version from MLflow into the `models` volume instead of training.
   Restart `prediction` and check the `model_version` it reports.
