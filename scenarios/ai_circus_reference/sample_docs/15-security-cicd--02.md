# 15 — Security, reliability and CI/CD - Why this matters

Source: AI Open Training, module 15-security-cicd (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/README.md

AI systems handle customer data, call paid APIs and can take actions. One leaked key, one unauthenticated endpoint or one untested change can be very expensive. Security and reliability are cheapest when they are automated and run on every commit.

Until now, anyone who could reach port 8080 could read every customer, the LLM key travelled as an
environment variable, and the agent did whatever text it read told it to do. This module closes
those three doors, and adds a pipeline so they stay closed:

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/15-security-cicd.svg" alt="Sign-in through oauth2-proxy and Keycloak, tokens checked by crm-api; layers against prompt injection; where secrets live; and the pipeline every pull request runs" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
 browser ─▶ proxy ─▶ signin (oauth2-proxy) ─▶ web ──user's token──▶ crm-api ✔ checks it
               │          │  not signed in?                              ▲
               │          └─▶ Keycloak login page (auth.localhost)        │ its own token
               │                 users, roles, clients; signs tokens      │
               └─▶ api.localhost ─▶ crm-api (no token: 401)          crm-mcp

llm-gateway: the key is a file in /run/secrets, not an environment variable
 the agent:   tool output is cleaned and marked as data; every write is checked by code
 every PR:    tests → red-team eval → build → scan → SBOM → (main) publish
```

</details>
