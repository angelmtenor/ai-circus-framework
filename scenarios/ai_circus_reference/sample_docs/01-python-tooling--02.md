# 01 — Python projects done right - Why this matters

Source: AI Open Training, module 01-python-tooling (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/01-python-tooling/README.md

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
