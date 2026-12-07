# 06 — RAG with scripts - Lab

Source: AI Open Training, module 06-rag-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/README.md

```text
10 questions · hit = expected document in the top 4 chunks
  keyword    90%
  vector    100%
  hybrid   100%
```

Same code, different documents. Ask it something about a module you have not done yet.

> **Memory note.** Embedding runs in batches of 16 texts on 4 CPU threads, peaking at ~650 MB of
> RAM. Embedding hundreds of texts in one batch, with every CPU thread, can need gigabytes and stall
> a laptop or a WSL machine that is also running Docker or Kubernetes. See `fastembed_embedder` in
> [`search.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/lab/src/crm_rag/search.py).

### Step 7 — Tests

```bash
make check
```

The tests replace the embedding model with a 10-line fake (hashed word counts) and the LLM with a
fake client: no download, no key, under 3 seconds. They check chunking, BM25, rank fusion, the
index round trip and that the prompt contains numbered sources.
