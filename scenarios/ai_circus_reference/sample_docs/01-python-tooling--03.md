# 01 — Python projects done right - Concepts

Source: AI Open Training, module 01-python-tooling (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/01-python-tooling/README.md

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/01-python-tooling.svg" alt="The acme_crm library (models, health, config, logging) called by thin shells (the CLI, later crm-api), with make check as the gate: ruff, pyrefly, pytest" width="100%"></p>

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
