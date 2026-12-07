<!-- AI Open Training, module 17-capstone (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/17-capstone/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/17-capstone.html -->

# 17 — Capstone: shape and ship

> **Goal:** shape and ship a small AI product of your own: choose the problem, decide what to build, build it in small batches and present it.
>
> **Level 3 (Production) · Rung 1 (scripts), 2 (local microservices), 3 (Docker Compose), 4 (Kubernetes) · ~8 h · Skills Map 4.1, 4.2, 4.3, 4.4**

## Why this matters

The Skills Map's fourth area is about judgement: what to build, in what order, and how to bring people along. Code is the easy part. This module asks you to own the outcome, from the one-pager to the demo.

In modules 00 to 16 someone else chose the problem (keep Acme Cloud's customers), the data (the
scenario), the technique (each module's) and the rung. Here you choose all four, and you defend
the choice. Everything you built is now a toolbox: the scripts of modules 03 to 08, the services
of 10 and 11, the stack of 12 to 15, the cluster of 16.

## Concepts

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/17-capstone.svg" alt="The build loop from a one-pager through weekly batches, demos to one real user and a build log; beside it, the four rungs, from scripts to Kubernetes" width="100%"></p>

### Problem first

Most failed AI products are good models for a problem nobody had. Before any code, write down:

| Question | A weak answer | A strong answer |
|---|---|---|
| Who has the pain? | "developers" | "the two senior reviewers of the Insights team" |
| Which decision does it support? | "insights about code" | "which of today's changes to review most carefully" |
| How will you know it works? | "users like it" | "reading the top 25% flagged finds 50% of the commits that later needed a fix" |
| What is it compared with? | nothing | "the size rule finds 40%" |

The last row matters most. A model without a **baseline** has no score: 0.5 F1 is great when the
simple rule gets 0.36, and useless when it gets 0.6.

### The one-pager

One page, ten sections: problem, users, decision, success metric, scope (in and **out**), approach,
rung, risks, cost, plan. If it does not fit on a page, the scope is too big. Writing "out" is the
hardest part, and the most useful: every item there is a week you get back.

The kit's `check-brief` reads your brief and points at the gaps anyone will ask about: no number
in the success metric, nothing out of scope, no rung, fewer than three risks, no cost. It cannot
tell you whether the idea is good. It makes sure the conversation about the idea can start.

### The build loop: small, demoable batches

```text
 one-pager ─▶ batch 1: a script, real data, a baseline ─▶ show it to ONE user ─▶ write down what changed
                 ▲                                                                  │
                 └────────── batch 2, 3, …: each one ends with something to show ◀──┘
```

A **batch** is a week or less and ends with a demo, not with "80% done". Show every batch to the
same real person, and write their feedback down the same day in the build log. The rubric grades
the loop, not only the result: "Prototype → MVP in small, demoable batches; feedback used".

### Choosing the rung

| Rung | Choose it when | Module |
|---|---|---|
| 1 Scripts | one user, data in files, results read by a person | 03–08 |
| 2 Local services | a second program must call it (an MCP client, a web page) | 10–11 |
| 3 Docker Compose | several services, a team, one machine | 12–15 |
| 4 Kubernetes | many users, uptime that matters, several machines | 16 |

Start on the lowest rung that meets a **real** need, and climb when a real need appears. Each rung
up costs time to build, to run and to explain. "It might need to scale" is not a need. "Thirty
people use it every morning and it was down twice" is.

### Product decisions

- **Build or buy.** A hosted model, an open-source tool or a SaaS product often beats a week of
  your code. Write down what you did not build, and why.
- **Cost per user.** Tokens × calls × users, plus hosting. Module 05 priced tokens and module 14
  measured them. Know the number before someone asks.
- **Risks.** Data (quality, leakage, privacy), model (wrong answers, bias, prompt injection),
  product (nobody uses it), cost. Name each one, and what you will do about it.

### Communicating and owning it

The demo is ten minutes: the problem in a user's words, the main path live, the metric against the
baseline, one architecture picture, an **honest limitations slide**, and the next step. Saying where
it fails earns more trust than any metric. Ownership means you unblock yourself: you ask early, you
cut scope when the week runs out, and you ship the smaller thing.

## The tracks

Pick one. All three are graded with the same rubric.

| Track | What you build | Start from |
|---|---|---|
| **Dev Copilot** | which commits will need a fix: a risk model on git history, diff summaries with an LLM, RAG over the code base | the kit's `dev-extract` (below) and modules 04, 05, 06 |
| **A new CRM scenario** | the CRM Copilot for another business (a gym, a SaaS for schools, a bank's small-business desk) | `scenarios/README.md` ("Add your own scenario"): new data, same code |
| **Your own domain** | a problem you or your team really have | the templates, and the module that fits your first batch |

## Lab

```bash
cd ~/ai-open-training/modules/17-capstone/lab
make setup
```

### Step 1 — Start your project

```bash
make new NAME=my-product
```

```text
✓ …/lab/projects/my-product: brief.md, build-log.md, eval-report.md, demo.md — start with the brief
```

| Template | Use it |
|---|---|
| `brief.md` | the one-pager, before any code |
| `build-log.md` | one entry per batch: built, shown to, feedback, changed because of it |
| `eval-report.md` | data, baseline, results, where it fails, limits |
| `demo.md` | the ten minutes, minute by minute |

Keep the project in your own copy of the repository (or in its own repository), under version
control from the first day.

### Step 2 — Write the brief, and check it

Read the example first: [`examples/dev-copilot/brief.md`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/17-capstone/lab/examples/dev-copilot/brief.md), a
filled brief for the Dev Copilot track. Then write yours, and check it:

```bash
make check-brief NAME=my-product
```

An empty template:

```text
✗ Title: give the product a name
✗ Problem: still empty
…
✗ Plan: still empty

11 to fix
```

Halfway there:

```text
✗ Success metric: no number. Give a target you can measure
✗ Scope: nothing listed as out. Saying what you will NOT build is the point
✗ Risks: 1 listed, give at least 3
! Rung: say why, and why not one rung higher

3 to fix
```

Done:

```text
✓ the brief answers the usual questions
```

Then show it to the person you named under **Users**, before you write code. Their first reaction
is your first feedback entry in `build-log.md`.

### Step 3 — Batch 1: data and a baseline (Dev Copilot track)

The hardest part of the Dev Copilot track is the dataset. The kit makes one from any git repository:
one row per commit, with features known **at the time of the commit**, and a label from the
**future**: did a fix commit change the same files in the next 30 days?

Try it on a real project's history (13 MB, read with `git log` only):

```bash
git clone --bare https://github.com/pallets/flask.git /tmp/flask.git
make dev-extract REPO=/tmp/flask.git
make dev-report
```

```text
✓ 3825 commits → …/lab/output/commits.csv (1333 needed a fix within 30 days)
{
  "commits": 3825,
  "train": 2677,
  "test": 1148,
  "positive_rate_test": 0.223,
  "rule_threshold_lines": 32,
  "flagged_share": 0.278,
  "precision": 0.323,
  "recall": 0.402,
  "f1": 0.358
}
```

Read it like module 04:

- **The split is by time**: the first 70% of commits to train, the last 30% to test. A random split
  would let the model learn from the future of the commits it is tested on.
- **22% of test commits needed a fix.** Flagging at random would give a precision of 0.22.
- **The baseline**: flag every commit bigger than 32 changed lines (the 75th percentile of the
  training commits). It flags 28% of the test commits and finds 40% of the ones that needed a fix.
  That is the number to beat.
- **The last 30 days are left out**: their future is not written yet, so they cannot be labelled.
  (This is why the kit finds 0 usable commits in a repository younger than 30 days.)

As a quick check that there is something to learn, an untuned LightGBM on the same features, flagging
the same 28%, reached an F1 of 0.51 (precision 0.46, recall 0.57) in our run. Tuning it with Optuna
and explaining it with SHAP, as in module 04, is your batch 2.

**Check the label by hand.** It is a cheap version of the SZZ algorithm, and it is noisy: a commit
called "fix typo" counts as a fix, and the fix may not be for the commit we blame. Open
`output/commits.csv`, take 20 rows with `needed_fix = 1`, read the commits (`git show <sha>`), and
write in your eval report how many labels you agree with. That number is a limit of every result
you show.

The features, all from the commit or its past:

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
[capstone rubric](https://github.com/angelmtenor/ai-open-training/blob/main/assessment/README.md#3-capstone-rubric-module-17): problem and product,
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

## Challenges

1. **A second scenario with no code changes.** If your product reads a scenario folder, add a
   second one (another repository, another business) and run everything again with only
   `--scenario` changed. What broke tells you what you hard-coded.
2. **Run it for a week.** Deploy it on the rung you chose, use it for real for five working days,
   and report: what it cost, what broke, how often people used it, and what you would change.
3. **Better labels.** Replace the file-level label with line-level blame (the real SZZ: `git blame`
   the lines a fix changed, and label the commits that wrote them). Compare the noise on the same
   20 commits.

## Done when…

- [ ] A brief, a working MVP, an eval report and a demo
- [ ] Graded with the capstone rubric in [assessment/](https://github.com/angelmtenor/ai-open-training/blob/main/assessment/README.md)

## Going further

- [AI Engineering Skills Map: Shaping the build](https://www.deeplearning.ai/resources/ai-engineering-skills)
- [AI Open Framework](https://github.com/angelmtenor/ai-circus-framework): ideas for scenarios at full scale
- [Shape Up](https://basecamp.com/shapeup): appetite, scope cuts and small batches
- [SZZ, unleashed](https://arxiv.org/abs/1903.01742): how the "which commit caused the bug" label is built properly, and its limits
- [Hidden technical debt in machine learning systems](https://papers.nips.cc/paper/5656-hidden-technical-debt-in-machine-learning-systems): why the model is the small box
