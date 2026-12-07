# 17 — Capstone: shape and ship - Lab

Source: AI Open Training, module 17-capstone (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/17-capstone/README.md

| Feature | Why it may matter |
|---|---|
| `n_files`, `n_dirs`, `lines_added`, `lines_deleted` | big, scattered changes are hard to review |
| `touches_tests`, `only_docs` | tests lower the risk; docs carry little |
| `is_fix` | fixes often need fixes |
| `files_prior_changes`, `files_prior_fixes`, `days_since_files_changed` | some files are hot spots |
| `author_prior_commits` | experience with this code base |
| `hour_utc`, `weekday`, `message_words` | late changes, terse messages |

### Step 4 — Batches 2 and up

What each batch brings is yours to decide. Reuse, don't rewrite:

| You need | Take it from |
|---|---|
| a tuned, explained model | module 04 (LightGBM, Optuna, SHAP, a time split) |
| an LLM summary with a schema | module 05 |
| retrieval over documents or code | module 06 (a new scenario folder with your documents) |
| an agent with tools and guardrails | module 07, and module 15's red team |
| evals and a quality gate | module 08 |
| an API, then a stack | modules 10–12 |
| scheduled data, a registry | module 13 |
| traces, metrics, cost | module 14 |
| sign-in, secrets, a pipeline | module 15 |
| a cluster | module 16 |

Every batch: run the evals against the baseline, write the build log, show it to your user.

### Step 5 — Present

Fill `demo.md` and `eval-report.md`, rehearse once with a timer, and present. The checklist below is
what you submit. Grading uses the
[capstone rubric](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/assessment/README.md#3-capstone-rubric-module-17): problem and product,
build loop, engineering base, AI quality, operations, security and responsibility, communication.

### Tests

```bash
make check
```

```text
16 passed
✓ check complete
```

The tests build a tiny git repository with known commits and check the labels, that every feature
uses only the past, and that the brief checker catches each gap.
