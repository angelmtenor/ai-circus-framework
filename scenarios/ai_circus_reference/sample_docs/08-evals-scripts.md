<!-- AI Open Training, module 08-evals-scripts (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/08-evals-scripts/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/08-evals-scripts.html -->

# 08 — Evals with scripts

> **Goal:** measure the quality of every LLM feature you built, and use the numbers to improve it
> on purpose.
>
> **Level 1 (AI with scripts) · Rung 1 (scripts) · ~3 h · Skills Map 1.4, 3.3**

## Why this matters

Without evals, every prompt change is a guess and every model upgrade is a risk. "I tried three
questions and it looked fine" is how bad answers reach customers. **Evaluation-driven
development** means you write the test set first, read the failures, change one thing, and keep
the change only if the numbers move the right way.

It is module 04's discipline (baseline, honest test set, error analysis) applied to LLMs. The
difference: LLM outputs are text, so "correct" needs more care to define.

## Concepts

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/08-evals-scripts.svg" alt="Golden sets run through the real code of modules 05 to 07, scored by code checks, an LLM judge and a human sample, then compared with thresholds.yaml to pass or fail" width="100%"></p>

### What to check, and how

Use the cheapest check that can decide:

| Check | Decides | Example in this lab | Cost |
|---|---|---|---|
| **Code** | Anything a rule can see | The answer contains "14 days"; it has a `[1]` citation; it says "I don't know…"; JSON is valid; every risk quotes a number | Free, instant, never wrong |
| **LLM as judge** | Judgement calls | "Is every claim supported by the sources?" | One model call per case; can be wrong |
| **Human** | Ground truth for the judge | You label 20 answers and compare with the judge | Your time: do it once, on a sample |

Most of this lab's metrics are code checks. The judge answers one narrow question
(faithfulness), with a reason, because a vague rubric gives vague grades.

### Golden sets

A golden set is a list of inputs with what a good output must have. Not the exact text: LLM wording
varies. **Properties**:

```yaml
- question: How long do new customers have to ask for a full refund?
  facts: [["14 days", "14-day", "fourteen days"]]      # any spelling counts
- question: What is the CEO's salary?
  refuse: true                                         # the documents do not say: refusing is correct
```

The lab has three: [`golden/rag.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/08-evals-scripts/lab/golden/rag.yaml) (12 questions, 2 to refuse),
[`golden/summaries.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/08-evals-scripts/lab/golden/summaries.yaml) (6 accounts, from high to low churn risk) and
[`golden/agent.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/08-evals-scripts/lab/golden/agent.yaml) (4 tasks, including one the human declines and one
that asks for something forbidden). Small on purpose: grow them with every real failure you see.

### What the suites run

The evals test the code you already wrote, unchanged, by importing modules 05, 06 and 07 as
packages:

| Suite | Runs | Metrics |
|---|---|---|
| `rag` | Module 06's `answer()` on each question | `facts`, `cited`, `refusals`, `faithful` (judge) |
| `summaries` | Module 05's `summarise()` on each account | `valid` (schema), `grounded` (every risk quotes a number) |
| `agent` | Module 07's agent, in a throwaway folder | `success` (the right tools ran), `violations_max` (forbidden tools that ran) |

### A quality gate

[`thresholds.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/08-evals-scripts/lab/thresholds.yaml) sets a minimum for each score. `make eval` exits with an
error if any score is below its minimum. In module 15 the same command runs in CI and blocks a
pull request that makes the Copilot worse.

### Cost is a metric

Every run prints its model calls, tokens and cost, and appends a line to `results.md`. A change
that adds 2 points of quality for 5× the cost may not be worth it.

## Lab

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

Then a prompt change. Edit module 06's [`prompts/answer.md`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/06-rag-scripts/lab/prompts/answer.md)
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

## Challenges

1. **Judge the judge.** Label `faithful` yourself for 10 RAG answers (`output/last_run.json`).
   How often does the judge agree? Improve the rubric in [`judge.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/08-evals-scripts/lab/src/crm_evals/judge.py)
   until it agrees on at least 9 of 10.
2. **A separate judge.** Set `EVAL_JUDGE_MODEL` to a different model than the one being tested.
   Do the faithfulness scores change?
3. **Regression cases.** Add the three hardest failures you saw to the golden sets, with a comment
   saying why each one is there.
4. **Course Copilot evals.** Add a RAG suite for the `course_docs` scenario, with five questions
   about this training.

## Done when…

- [ ] `make eval` prints one table across RAG, summaries and agent, and writes `results.md`
- [ ] You tagged every failure of a run and fixed the most common tag
- [ ] You improved one score with a change you can explain, and `results.md` shows it
- [ ] A deliberate quality drop failed the command with exit code 1
- [ ] `make check` is green

## Going further

- [Hamel Husain: Your AI product needs evals](https://hamel.dev/blog/posts/evals/)
- [Anthropic: define success criteria and build evaluations](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests)
- [Eugene Yan: evaluating LLM-based applications](https://eugeneyan.com/writing/llm-evaluators/)
- Evaluation platforms, once a script is not enough: [Langfuse](https://langfuse.com/docs) (traces with scores; see also module 14), [Opik](https://github.com/comet-ml/opik), [Giskard](https://github.com/Giskard-AI/giskard-oss)
