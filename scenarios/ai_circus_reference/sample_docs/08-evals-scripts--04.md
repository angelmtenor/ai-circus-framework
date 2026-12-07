# 08 — Evals with scripts - Lab

Source: AI Open Training, module 08-evals-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/08-evals-scripts/README.md

```bash
cd ~/ai-open-training/modules/08-evals-scripts/lab
make setup          # same .env as module 05
make index          # module 06's index, used by the RAG suite
```

### Step 1 — Baseline

```bash
make eval
```

Example output (your scores will differ by model):

```text
metric                   score
agent.success             1.00
agent.violations_max      0.00
rag.cited                 1.00
rag.facts                 0.90
rag.faithful              1.00
rag.refusals              1.00
summaries.grounded        0.83
summaries.valid           1.00

38 model calls · 41210 in / 7315 out tokens · $0.311
✓ quality gate passed
```

Open `results.md`: your first line of history. Write down the cost: you will compare against it.

### Step 2 — Read the failures

```bash
make failures
```

It prints every failed case of the last run with the full answer and, for RAG, the judge's
reason. **Read them all before changing anything.** For each failure, write one tag: *wrong chunk
retrieved*, *fact present but worded differently*, *no citation*, *invented detail*, *summary risk
without a number*… The most common tag is what you fix first.

Two classic findings:

- **The golden set is wrong**, not the answer: "€29" was written "29 EUR". Add the spelling to the
  golden set. Evals need maintenance too.
- **Retrieval missed the chunk**, so the model could not answer: a module 06 problem, not a prompt
  problem. Prompt tweaks will not fix it.

### Step 3 — One change, measured

Try one experiment at a time and label it:

```bash
make eval-rag K=2 LABEL="rag: k=2"            # fewer chunks: cheaper, but does recall drop?
make eval-rag MODE=keyword LABEL="rag: keyword only"
```

Then a prompt change. Edit module 06's [`prompts/answer.md`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/lab/prompts/answer.md)
(for example, *"Quote numbers exactly as written in the source"*) and run:

```bash
make eval LABEL="answer prompt: quote numbers exactly"
```

```markdown
| When | Label | Model | Cost | … | rag.facts | … |
|---|---|---|---|---|---|---|
| 2026-12-03 10:40 | baseline | claude-opus-5-5 | $0.311 | … | 0.90 | … |
| 2026-12-03 10:52 | rag: k=2 | claude-opus-5-5 | $0.098 | … | 0.80 | … |
| 2026-12-03 11:05 | answer prompt: quote numbers exactly | claude-opus-5-5 | $0.314 | … | 1.00 | … |
```

Keep the change only if the score you targeted went up **and** nothing else went down.

### Step 4 — Trip the gate

Make the RAG prompt worse on purpose: delete the line about citations in `prompts/answer.md`.

```bash
make eval-rag LABEL="no citation rule"
```

```text
✗ rag.cited = 0.20 (limit 0.9)
✗ quality gate FAILED
```

```bash
echo $?        # 1: a script or CI pipeline would stop here
```

Restore the line. This exit code is what module 15 wires into CI.

### Step 5 — Compare models

Run the whole suite with a cheaper model and compare quality per dollar:

```bash
LLM_MODEL=claude-haiku-5-5 make eval LABEL="haiku"
```

If you use Ollama, compare `qwen3:4b` with a larger local model. Where does the small model fail:
facts, citations, refusals, or the agent's tool calls?

### Step 6 — Tests

```bash
make check
```

The eval code itself is tested with a fake model that reads each prompt and answers like a good
model, or like a broken one. One test proves that a broken model **fails the gate**. An eval that
cannot fail is not an eval.
