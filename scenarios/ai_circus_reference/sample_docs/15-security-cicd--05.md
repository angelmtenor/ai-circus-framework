# 15 — Security, reliability and CI/CD - Concepts

Source: AI Open Training, module 15-security-cicd (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/README.md

**Continuous integration**: every change is tested automatically before it is merged.
**Continuous delivery**: every change that passes is packaged and ready to deploy. The pipeline
is two workflow files:

| Workflow | Runs | Jobs |
|---|---|---|
| [`ci.yml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/.github/workflows/ci.yml) | every push and pull request | `check` (`make check`: lint, every lab's tests, the site), `gitleaks` |
| [`crm-copilot.yml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/.github/workflows/crm-copilot.yml) | changes to the services' labs | `Red-team eval` → `Image <name>` × 6: build, scan, SBOM, and on `main` publish to GHCR |

**Branch protection** makes the pipeline binding: no merge into `main` unless every required
check is green.
