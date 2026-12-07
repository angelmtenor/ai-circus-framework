# 09 — Architecture: from scripts to a system - Concepts

Source: AI Open Training, module 09-architecture (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/README.md

| | Rung 1: scripts | Rung 2: local services | Rung 3: Docker Compose | Rung 4: Kubernetes |
|---|---|---|---|---|
| A service is | A CLI command | A process (`uvicorn`) | A container | A pod behind a Service |
| State lives in | Files in `output/` | Files | Volumes, Postgres, Qdrant | Persistent volumes |
| Config comes from | `.env` | Environment variables | `env_file`, secrets | ConfigMaps, Secrets |
| Start it with | `make …` | `make run-all` | `docker compose up` | `kubectl apply -k` |

Configuration in environment variables, never in code, is what makes this possible (the
[Twelve-Factor App](https://12factor.net/config)).

### Decisions and diagrams as code

- An **Architecture Decision Record (ADR)** is one short page per important decision: context,
  options, decision, consequences. It answers the question every newcomer asks: *"why is it like
  this?"* ADRs are never edited later: a new ADR supersedes an old one.
- **Diagrams as code:** diagrams generated from text (here, from the YAML, in
  [Mermaid](https://mermaid.js.org/)) live in git, are reviewed in pull requests, and never drift
  from the design. GitHub draws them.
- **Rules as code:** each rule in [`rules.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/src/crm_arch/rules.py) is a small function. A
  design change that breaks one fails `make design`, in CI too. These are sometimes called
  *architecture fitness functions*.
