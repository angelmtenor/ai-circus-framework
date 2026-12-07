# 08 — Evals with scripts - Concepts

Source: AI Open Training, module 08-evals-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/08-evals-scripts/README.md

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/08-evals-scripts.svg" alt="Golden sets run through the real code of modules 05 to 07, scored by code checks, an LLM judge and a human sample, then compared with thresholds.yaml to pass or fail" width="100%"></p>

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

The lab has three: [`golden/rag.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/08-evals-scripts/lab/golden/rag.yaml) (12 questions, 2 to refuse),
[`golden/summaries.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/08-evals-scripts/lab/golden/summaries.yaml) (6 accounts, from high to low churn risk) and
[`golden/agent.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/08-evals-scripts/lab/golden/agent.yaml) (4 tasks, including one the human declines and one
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

[`thresholds.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/08-evals-scripts/lab/thresholds.yaml) sets a minimum for each score. `make eval` exits with an
error if any score is below its minimum. In module 15 the same command runs in CI and blocks a
pull request that makes the Copilot worse.

### Cost is a metric

Every run prints its model calls, tokens and cost, and appends a line to `results.md`. A change
that adds 2 points of quality for 5× the cost may not be worth it.
