# 01 — Python projects done right - Lab

Source: AI Open Training, module 01-python-tooling (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/01-python-tooling/README.md

### Step 1 — Feel what uv creates

In a scratch folder outside the course repo:

```bash
cd /tmp && uv init --package hello-pkg && cd hello-pkg
tree -a -I .git        # or: ls -la src/hello_pkg
uv run hello-pkg       # prints "Hello from hello-pkg!"
cat pyproject.toml
```

Look for `[project.scripts]`. That line is what turns a function into a terminal command.

### Step 2 — Run the reference project

```bash
cd ~/ai-open-training/modules/01-python-tooling/lab
make help
make setup
make run
```

Expected output:

```text
… INFO    acme_crm.health — Loaded 5 customers from data/sample_customers.csv
ID     Customer             Plan        Health
C005   Harbor Analytics     enterprise      24
C003   Pinecrest Foods      starter         32
C002   Northgate Clinics    business        42
C004   Solaris Retail       business        68
C001   Bluefin Logistics    enterprise      87
```

Open `src/acme_crm/health.py` and read `health_score()`. It is a transparent rule: usage,
recency, support load and sentiment, weighted. In module 04, a trained churn model has to beat
it.

### Step 3 — The quality gate

```bash
make check
```

This runs `lint` (ruff), `typecheck` (pyrefly) and `test` (pytest with coverage). It must be
green before any change is considered done, by you or by an agent. The 7 skipped tests are your
exercise in step 6.

### Step 4 — Break it on purpose

Make each change below, run `make check`, read the message, then undo it with `git checkout -- .`
or by hand.

| Change | Which gate catches it |
|---|---|
| Add `import os` at the top of `health.py` | ruff: unused import (`F401`) |
| Change `return round(score)` to `return str(round(score))` | pyrefly: wrong return type |
| Change the `usage` weight from 40 to 50 | pytest: the perfect customer no longer scores 100 |
| Add `print("debug")` inside `health_score` | ruff: `T201`, use logging |
| Change a plan in `data/sample_customers.csv` to `platinum` | `make run` fails loudly with a validation error |

Every one of these mistakes ships silently in a project without gates.

### Step 5 — Configuration and logging

Settings come from `ACME_*` environment variables or from `.env`:

```bash
ACME_LOG_FORMAT=json make run
ACME_LOG_LEVEL=WARNING make run
ACME_ENV=staging uv run acme-crm info   # rejected: env must be dev, test or prod
```

The JSON line is what log collectors read. You will use it in module 14 (observability).

### Step 6 — Test first: implement `risk_band()`

`risk_band(score)` maps a health score to `"high"`, `"medium"` or `"low"` risk. It currently
raises `NotImplementedError`.

1. Open `tests/test_exercises.py`, read the tests (they are the specification) and **delete the
   `pytestmark = …` line**.
2. `make test` shows red tests. This is normal.
3. Implement `risk_band()` in `src/acme_crm/health.py` until `make check` is green.
4. Add a `Risk` column to the `health` command in `cli.py`, and a test for it in
   `tests/test_cli.py`.

Stuck? See [lab/solutions.md](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/01-python-tooling/lab/solutions.md), but only after a real attempt.

### Step 7 — Make it your own repository, with hooks

Copy the lab out of the course so that it becomes your project:

```bash
cp -r ~/ai-open-training/modules/01-python-tooling/lab ~/acme-crm && cd ~/acme-crm
git init && make setup            # make setup also installs the pre-commit hooks now
git add . && git commit -m "feat: initial acme-crm package"
```

Watch the hooks run on the commit. Then test the secret scanner: add a line to any file that
contains a string shaped like a real token, for example `ghp_` followed by 36 random letters and
digits, and try to commit it. `gitleaks` blocks the commit. Remove the line afterwards.

**Branches.** Work on a branch per change and merge when the gate is green:
