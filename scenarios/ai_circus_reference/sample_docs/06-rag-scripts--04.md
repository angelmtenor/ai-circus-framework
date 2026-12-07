# 06 — RAG with scripts - Lab

Source: AI Open Training, module 06-rag-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/README.md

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

Judging five searches by eye does not scale. [`questions/acme_crm.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/lab/questions/acme_crm.yaml)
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
