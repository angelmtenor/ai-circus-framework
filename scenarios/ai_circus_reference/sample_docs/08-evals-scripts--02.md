# 08 — Evals with scripts - Why this matters

Source: AI Open Training, module 08-evals-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/08-evals-scripts/README.md

Without evals, every prompt change is a guess and every model upgrade is a risk. "I tried three
questions and it looked fine" is how bad answers reach customers. **Evaluation-driven
development** means you write the test set first, read the failures, change one thing, and keep
the change only if the numbers move the right way.

It is module 04's discipline (baseline, honest test set, error analysis) applied to LLMs. The
difference: LLM outputs are text, so "correct" needs more care to define.
