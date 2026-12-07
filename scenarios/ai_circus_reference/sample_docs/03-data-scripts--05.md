# 03 — Data with scripts - Lab

Source: AI Open Training, module 03-data-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/03-data-scripts/README.md

```bash
uv run python - <<'EOF'
import os, time, polars as pl
for f in ("../../../scenarios/acme_crm/data/raw/interactions.csv", "output/silver/interactions.parquet"):
    t = time.perf_counter()
    df = pl.read_csv(f) if f.endswith(".csv") else pl.read_parquet(f)
    ms = (time.perf_counter() - t) * 1000
    print(f"{os.path.basename(f):22} {os.path.getsize(f) / 1024:6.0f} KB {ms:6.1f} ms  date type: {df['date'].dtype}")
EOF
```

Typical result: the Parquet file is about 20× smaller, faster to read, and its `date` column is a
real `Date` instead of text.
