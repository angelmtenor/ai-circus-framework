<!-- AI Open Training, module 01-python-tooling (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/01-python-tooling/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/01-python-tooling.html -->

# 01 — Python projects done right

> **Goal:** build and understand the project structure that every later lab and every serious
> Python project in this course shares: package layout, configuration, logging, tests, linters,
> a Makefile, git hooks and a scaffold.
>
> **Level 0 · Rung 1 (scripts) · ~4 h · Skills Map 2.3, 2.4, 2.5**

## Why this matters

A coding agent writes code at the speed of thought, but it follows the structure it finds. Put it
in a well-organised project with tests, linters and written conventions, and it produces work you
can trust. Put it in a folder of loose scripts and it produces more loose scripts, faster.

This module is about that base. It is the least glamorous module in the course and the one that
pays off most. Everything here is standard practice, and none of it is specific to AI:

| Practice | Tool | What it saves you from |
|---|---|---|
| One way to install and run | `uv` + `pyproject.toml` + `uv.lock` | "Works on my machine", broken installs |
| Code that is importable and testable | `src/` layout, library vs CLI split | Scripts nobody can reuse or test |
| Settings in one validated place | `pydantic-settings` + `.env` | `os.getenv` scattered everywhere, crashes halfway through a run |
| Logs instead of prints | `logging` (text or JSON) | Debugging blind in production |
| Style and bug checks | `ruff` (lint + format) | Review time spent on commas |
| Type checks | `pyrefly` | A whole class of bugs, found before running |
| Proof that it works | `pytest` + coverage | Fear of changing anything |
| One entry point for every task | `Makefile` | Tribal knowledge about which command to run |
| Checks before every commit | `pre-commit` + `gitleaks` | Broken commits and leaked secrets |
| A repeatable starting point | a **scaffold** (cookiecutter) | Re-deciding all of the above for every new project |

## Concepts

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/01-python-tooling.svg" alt="The acme_crm library (models, health, config, logging) called by thin shells (the CLI, later crm-api), with make check as the gate: ruff, pyrefly, pytest" width="100%"></p>

### Anatomy of the lab project

```text
lab/
├── pyproject.toml          what the project is: name, dependencies, tool settings, CLI entry points
├── uv.lock                 exact versions of every dependency (commit it)
├── Makefile                every task: setup, lint, test, check, run
├── .env.example            documented settings; copied to .env (gitignored)
├── .pre-commit-config.yaml checks that run on every commit
├── data/
│   └── sample_customers.csv
├── src/
│   └── acme_crm/           the package: importable, installable, testable
│       ├── __init__.py
│       ├── config.py       typed settings
│       ├── logging.py      logging setup
│       ├── models.py       domain models (validated)
│       ├── health.py       business logic (no I/O inside the formula)
│       └── cli.py          thin command-line shell around the library
└── tests/                  one test file per module, plus shared fixtures
```

Three ideas make this structure work:

1. **`src/` layout.** The package lives in `src/acme_crm`, not at the repo root. Tests then
   import the *installed* package, as a user would, so a missing file or a wrong import shows up
   in your tests and not after release.
2. **Library vs shell.** `health.py` knows nothing about the terminal. `cli.py` parses arguments
   and prints. In module 10 a web service wraps the same library, and nothing in `health.py`
   changes.
3. **Validate at the boundary.** Data enters through `Customer`, a Pydantic model. A bad row fails
   immediately with a clear message, instead of producing a wrong score three steps later.

### uv in one minute

`uv` replaces `pip`, `venv`, `pyenv` and `pip-tools` with one fast tool:

```bash
uv init --package my-project   # new project with src/ layout
uv add httpx                   # add a dependency (updates pyproject.toml and uv.lock)
uv add --dev pytest            # a development-only dependency
uv sync                        # create .venv and install exactly what uv.lock says
uv run pytest                  # run a command inside the project's environment
```

You never activate a virtual environment by hand. `uv run` does it.

## Lab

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

Stuck? See [lab/solutions.md](https://github.com/angelmtenor/ai-open-training/blob/main/modules/01-python-tooling/lab/solutions.md), but only after a real attempt.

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

```bash
git switch -c feat/risk-column
# … change, make check …
git commit -am "feat: show risk band in health command"
git switch main && git merge feat/risk-column
```

**Commit messages.** The `feat:` prefix above is a [Conventional Commit](https://www.conventionalcommits.org/):
a type (`feat`, `fix`, `docs`, `test`, `refactor`…), a colon, then what the change does. The history
then reads like a list of features and fixes, and writing release notes from it is easy.

**Versions and releases.** When the project is ready to share, give it a version and a tag. Use
[Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`. A fix bumps PATCH, a new feature
bumps MINOR, and a change that breaks the people who use your project bumps MAJOR. Before 1.0.0,
anything may still change. Write what changed for people, not for git, in a `CHANGELOG.md`:

```markdown
# Changelog

## v0.1.0 — 2026-12-07

### Added
- `health` command with a risk band per customer.
```

Then set `version = "0.1.0"` in `pyproject.toml`, commit, and tag that commit:

```bash
git commit -am "release: v0.1.0"
git tag -a v0.1.0 -m "v0.1.0"
git tag              # v0.1.0
```

**git-flow, for teams.** Larger teams keep two long-lived branches. `main` only ever holds
released versions, each one tagged. `develop` is where finished features meet. Work happens on
short branches: `feature/*` off `develop`, `release/*` to prepare a version (bump it, write the
changelog), and `hotfix/*` off `main` for an urgent fix. Every branch lands through a pull
request whose checks are green. The open-source repositories this course links to work this way;
the [git-flow model](https://nvie.com/posts/a-successful-git-branching-model/) explains why. You
will automate the gate in CI in module 15.

### Step 8 — Scaffolds: never start from an empty folder again

Everything in this lab, including the layout, Makefile, hooks, lint rules, config and logging, is
the same in every project. A **scaffold** (project template) generates it in seconds, so each new
project starts at the quality bar instead of working towards it.

Generate a project from an open-source template that follows these conventions and adds more
(Dockerfile, CI, security scanning, `AGENTS.md` for coding agents):

```bash
cd /tmp
uvx cookiecutter https://github.com/angelmtenor/ai-circus-template
# answer the prompts, then:
cd <your-project-slug> && make setup && make check
```

Compare the generated tree with this lab. What does it add? Which of those additions would you
want in every project?

> 💡 Scaffolds matter even more with coding agents. A template that ships `AGENTS.md`, a Makefile
> and a green `make check` gives the agent a clear definition of "done" from the first minute.
> Module 02 builds on this.

## Challenges

1. **JSON output.** Add `--format json` to the `health` command, test it, and pipe it into `jq`.
2. **Another rule.** Enterprise customers with fewer than 50% active seats are always high risk,
   whatever their score. Write the test first.
3. **Your own scaffold.** Turn this lab into a cookiecutter template (`{{cookiecutter.package_name}}`
   in place of `acme_crm`) and generate a second project from it.
4. **Raise the bar.** Increase `--cov-fail-under` to 95 and make it pass with meaningful tests, not
   by testing trivia.

## Done when…

- [ ] `make check` is green with the exercise tests enabled
- [ ] The `health` command shows a `Risk` column, covered by a test
- [ ] You can explain why the package lives under `src/` and why `cli.py` contains no business logic
- [ ] `~/acme-crm` is a git repository whose pre-commit hooks run on every commit
- [ ] `~/acme-crm` has a `CHANGELOG.md` and a `v0.1.0` tag
- [ ] You generated a project from a cookiecutter template and ran its `make check`

## Going further

- [uv docs](https://docs.astral.sh/uv/) · [Ruff rules](https://docs.astral.sh/ruff/rules/) · [pytest](https://docs.pytest.org/) · [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [Python Packaging User Guide: src layout vs flat layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/)
- [The Twelve-Factor App](https://12factor.net/), especially config, logs and dev/prod parity
- [Conventional Commits](https://www.conventionalcommits.org/) · [Semantic Versioning](https://semver.org/) · [Keep a Changelog](https://keepachangelog.com/)
- [ai-circus](https://github.com/angelmtenor/ai-circus): a small reference backend that applies these conventions to
  GenAI code, and a [landscape of tools beyond this course](https://github.com/angelmtenor/ai-circus/blob/main/reference/landscape.md#engineering-and-infrastructure)
