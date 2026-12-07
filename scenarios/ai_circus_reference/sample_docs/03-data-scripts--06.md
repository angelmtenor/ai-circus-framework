# 03 — Data with scripts - Challenges

Source: AI Open Training, module 03-data-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/03-data-scripts/README.md

1. **A new contract rule.** `discount_pct` must be 0 on the Starter plan unless the customer is in
   Education. Add it, write a test that fails first, and see whether any real rows break it.
2. **A new gold feature.** Add `seats_growth_6m` (seats now vs six months before the snapshot).
   Prove it does not leak with a test like the existing one.
3. **Incremental ingestion.** Skip inbox files whose checksum is already in the manifest.
4. **A second gold table.** `monthly_kpis`: one row per month with active customers, MRR, new and
   churned customers. Check the grain twice.
