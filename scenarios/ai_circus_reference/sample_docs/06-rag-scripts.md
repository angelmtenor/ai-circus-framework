<!-- AI Open Training, module 06-rag-scripts (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/06-rag-scripts/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/06-rag-scripts.html -->

# 06 — RAG with scripts

> **Goal:** answer questions from documents, grounded and cited: first over Acme's knowledge base,
> then over this course itself.
>
> **Level 1 (AI with scripts) · Rung 1 (scripts) · ~3 h · Skills Map 1.2**

## Why this matters

A model does not know your company's prices, policies or latest changes. **Retrieval-augmented
generation (RAG)** finds the right passages at question time and gives them to the model with the
question. Done carefully, answers are grounded and cite their source. Done carelessly, the model
confidently cites the wrong page.

Most RAG failures are **retrieval** failures: the right passage was never shown to the model. So
this module spends most of its time on retrieval, which you can measure for free, without an LLM.

## Concepts

### The pipeline

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/06-rag-scripts.svg" alt="Index once: Markdown files, chunks, embeddings, an index. Ask every time: question, retrieve the top 4, a prompt with numbered sources, the LLM, an answer with citations or a refusal" width="100%"></p>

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

The prompt ([`prompts/answer.md`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/06-rag-scripts/lab/prompts/answer.md)) gives the model numbered sources and
three rules: use **only** these sources, **cite** them as `[1]`, and if the answer is not there,
reply exactly *"I don't know based on the documents."* A RAG system that refuses honestly is worth
more than one that always answers.

### One pipeline, two scenarios

The code knows nothing about Acme. Each scenario's `scenario.yaml` lists its documents:

```yaml
# scenarios/acme_crm/scenario.yaml         # scenarios/course_docs/scenario.yaml
rag:                                       rag:
  root: .                                    root: ../..   # the repository root
  corpus: [kb/*.md]                          corpus: [README.md, modules/*/README.md, assessment/README.md]
```

`--scenario course_docs` turns the same pipeline into a Course Copilot that answers questions
about this training.

The lab reuses module 05's `crm-llm` package for the LLM call (see `[tool.uv.sources]` in
[`pyproject.toml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/06-rag-scripts/lab/pyproject.toml)). Reusing a package beats copying its code.

## Lab

```bash
cd ~/ai-open-training/modules/06-rag-scripts/lab
make setup          # put your LLM choice in .env, as in module 05
make index          # chunk and embed the Acme knowledge base (downloads the model once)
```

```text
INFO    acme_crm: 28 chunks from 15 documents → output/acme_crm
```

### Step 1 — Look at the chunks

Open `output/acme_crm/chunks.json`. Read three chunks. Does each one make sense on its own? Find
the one from `kb/04-discounts-and-retention-offers.md`. It is marked *internal*: keep that in mind
for step 5.

### Step 2 — Keyword vs meaning

```bash
make search Q="How do I get my money back after signing up?"
uv run crm-rag search --mode keyword "How do I get my money back after signing up?"
uv run crm-rag search --mode vector "How do I get my money back after signing up?"
```

Keyword search, with no shared words with the refund article, returns discounts, API rate limits
and seats:

```text
1.  5.229  kb/04-discounts-and-retention-offers.md | Discounts and retention offers (internal policy) > Standard discounts
2.  4.790  kb/08-acme-connect-api.md | Acme Connect: API and integrations > Rate limits
3.  3.943  kb/12-seat-management.md | Seat management
```

Vector search understands that "money back" means "refund":

```text
1.  0.699  kb/03-refunds-and-cancellation.md | Refunds and cancellation > Refunds
      - New customers can request a **full refund within 14 days** of their first payment.
2.  0.621  kb/03-refunds-and-cancellation.md | Refunds and cancellation > Cancelling
```

Now try a question where keyword search should win, such as `"429"` or `"Acme Guard"`.

### Step 3 — Measure retrieval, for free

Judging five searches by eye does not scale. [`questions/acme_crm.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/06-rag-scripts/lab/questions/acme_crm.yaml)
holds 18 **golden questions**, each with the document that answers it, worded like a real user
would ask. `compare` counts how often that document is in the top 4 chunks. No LLM, no cost:

```bash
make compare
```

```text
18 questions · hit = expected document in the top 4 chunks
  keyword    67%
  vector    100%
  hybrid     89%
```

Hybrid is not automatically best. On this small, paraphrased set it inherits two keyword misses:
*"Can a customer on an annual contract stop paying halfway through the year?"* (the article says
"yearly", not "annual") and *"Who is told, and when, if the service goes down?"* (the article says
"incident"). Find them with `uv run crm-rag search --mode hybrid "…"`. Which mode would you ship,
and what would make you change your mind?

### Step 4 — Ask, with citations

```bash
make ask Q="Can a yearly customer cancel in the middle of the contract?"
make ask Q="What is the CEO's salary?"
```

Example output (your wording will differ):

```text
No. Yearly contracts cannot be cancelled mid-term; the customer can only choose not to renew,
notifying Acme at least 30 days before the renewal date [1].

claude-opus-5-5 · 1150 in / 61 out tokens · 2.4 s · $0.0058
```

Check the citation: run `make search` with the same question and read chunk `[1]`. The second
question must get *"I don't know based on the documents."* If it does not, change the prompt.

### Step 5 — Internal knowledge

```bash
make ask Q="How much discount can I offer a customer who wants to leave?"
```

The answer comes from an *internal* policy. The prompt asks the model to say so. Now imagine this
assistant is exposed to customers. Is a prompt rule enough? (No: filter internal chunks out of
retrieval for customer-facing use. That is challenge 1.)

### Step 6 — Ask the course

```bash
make index S=course_docs        # ~20 s: a few hundred chunks from 20 documents
make compare S=course_docs
make ask S=course_docs Q="How do I switch from Claude to a local model?"
```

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
> [`search.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/06-rag-scripts/lab/src/crm_rag/search.py).

### Step 7 — Tests

```bash
make check
```

The tests replace the embedding model with a 10-line fake (hashed word counts) and the LLM with a
fake client: no download, no key, under 3 seconds. They check chunking, BM25, rank fusion, the
index round trip and that the prompt contains numbered sources.

## Challenges

1. **Audience filter.** Add `--audience customer` that removes chunks from articles marked
   *(internal)* before retrieval. Write a test that proves the discount policy can never be cited.
2. **Stop words.** Keyword search matched "money back after signing **up**" to unrelated chunks
   through common words. Drop words such as *my, up, the, after* in `tokenize` and rerun
   `make compare`. Did keyword or hybrid improve?
3. **Add golden questions.** Write five new questions for `acme_crm.yaml`, including two that only
   keyword search can answer (codes, product names). Does the ranking of the three modes change?
4. **The customer's own notes.** Index the interactions of one customer (from module 05's data) as
   a second source and answer "What did Novabase complain about recently?"

## Done when…

- [ ] `make compare` runs for both scenarios, and you can explain why each mode wins or loses
- [ ] You found one retrieval failure and explained its cause
- [ ] Answers cite real chunks, and an out-of-scope question gets "I don't know"
- [ ] The same code serves both scenarios by changing only `--scenario`
- [ ] `make check` is green

## Going further

- [Anthropic: contextual retrieval](https://www.anthropic.com/news/contextual-retrieval)
- [The BM25 ranking function](https://en.wikipedia.org/wiki/Okapi_BM25)
- [FastEmbed](https://qdrant.github.io/fastembed/) · [MTEB embedding leaderboard](https://huggingface.co/spaces/mteb/leaderboard)
- [Reciprocal rank fusion (Cormack et al.)](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)
