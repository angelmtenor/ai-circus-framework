# 06 — RAG with scripts - Concepts

Source: AI Open Training, module 06-rag-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/README.md

### The pipeline

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/06-rag-scripts.svg" alt="Index once: Markdown files, chunks, embeddings, an index. Ask every time: question, retrieve the top 4, a prompt with numbered sources, the LLM, an answer with citations or a refusal" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
 index (once)                               ask (every question)
 ───────────                                ────────────────────
 Markdown files                             question
   │ chunk by heading                         │ retrieve: top 4 chunks (keyword, vector or hybrid)
   ▼                                          ▼
 chunks + embeddings ──► output/<scenario>/  numbered sources + question ──► LLM ──► answer with [1][2]
```

</details>

### Do you even need retrieval?

The whole Acme knowledge base is about 2,000 words. That fits easily in one prompt. Retrieval
starts to pay off when the documents no longer fit, cost too much to send every time, or change
often. This course is already ~18,000 words; a real company wiki is far bigger. Learn RAG on a
small corpus you can read yourself, then scale it.

### Chunking

Documents are split into **chunks**, here one per Markdown heading, and long sections are split by
paragraph (at most ~250 words). Each chunk keeps its **source** (file) and starts with its title and
section, such as `Refunds and cancellation > Refunds`. That way a chunk still makes sense on its
own, and every answer can say exactly where it came from.

### Three ways to retrieve

| Method | How it works | Good at | Misses |
|---|---|---|---|
| **Keyword (BM25)** | Shared words, rare words count more | Names, codes, exact terms ("SSO", "429") | Synonyms: "money back" ≠ "refund" |
| **Vector** | An **embedding** model turns text into 384 numbers; similar meaning = nearby vectors | Paraphrases, other wordings | Exact codes, rare names; needs a model |
| **Hybrid** | Run both and merge the two rankings (reciprocal rank fusion) | Usually the safest default | Can inherit a bad keyword ranking |

The embedding model here is `bge-small-en-v1.5`: 65 MB, runs on the CPU, downloaded once.

### Grounded answers

The prompt ([`prompts/answer.md`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/lab/prompts/answer.md)) gives the model numbered sources and
three rules: use **only** these sources, **cite** them as `[1]`, and if the answer is not there,
reply exactly *"I don't know based on the documents."* A RAG system that refuses honestly is worth
more than one that always answers.

### One pipeline, two scenarios

The code knows nothing about Acme. Each scenario's `scenario.yaml` lists its documents:

```yaml
rag:                                       rag:
  root: .                                    root: ../..   # the repository root
  corpus: [kb/*.md]                          corpus: [README.md, modules/*/README.md, assessment/README.md]
```

`--scenario course_docs` turns the same pipeline into a Course Copilot that answers questions
about this training.

The lab reuses module 05's `crm-llm` package for the LLM call (see `[tool.uv.sources]` in
[`pyproject.toml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/lab/pyproject.toml)). Reusing a package beats copying its code.
