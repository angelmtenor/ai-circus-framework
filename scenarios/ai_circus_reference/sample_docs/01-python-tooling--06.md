# 01 — Python projects done right - v0.1.0 — 2026-12-07

Source: AI Open Training, module 01-python-tooling (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/01-python-tooling/README.md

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

Generate a project from [AI Open Starter](https://github.com/angelmtenor/ai-circus-template), an
open-source template that follows these conventions and adds more (Dockerfile, CI, security
scanning, `AGENTS.md` for coding agents):

```bash
cd /tmp
uvx cookiecutter https://github.com/angelmtenor/ai-circus-template
cd <your-project-slug> && make setup && make check
```

Compare the generated tree with this lab. What does it add? Which of those additions would you
want in every project?

> 💡 Scaffolds matter even more with coding agents. A template that ships `AGENTS.md`, a Makefile
> and a green `make check` gives the agent a clear definition of "done" from the first minute.
> Module 02 builds on this.
