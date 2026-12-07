# 05 — LLM foundations with scripts - Lab

Source: AI Open Training, module 05-llm-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/README.md

### Step 6 — Swap the provider

Switch `.env` to the other option (Claude ↔ Ollama) and repeat steps 1, 2 and 4. Note quality,
speed and cost in a small table. Small local models often break the JSON (watch the retry) or
skip a tool call.

### Step 7 — Tests without an API key

```bash
make check
```

The tests use a **fake client** ([`tests/conftest.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/lab/tests/conftest.py)) that returns
scripted replies. Tests must be fast, free and repeatable, so they never call a paid API. The fake
also lets you test the hard paths, such as invalid JSON or a tool loop that never ends.
