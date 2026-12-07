# 17 — Capstone: shape and ship - Lab

Source: AI Open Training, module 17-capstone (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/17-capstone/README.md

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

Read the example first: [`examples/dev-copilot/brief.md`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/17-capstone/lab/examples/dev-copilot/brief.md), a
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
