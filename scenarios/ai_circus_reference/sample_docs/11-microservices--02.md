# 11 — Microservices that talk to each other - Why this matters

Source: AI Open Training, module 11-microservices (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/README.md

Separate services can be deployed, scaled and owned independently, but every network call can now be slow or fail. Building the habits for that (contracts, timeouts, retries, graceful degradation) is what makes a distributed system dependable.

In module 10, `crm-api` was alone. Here it gets the three AI services from the
[module 09 design](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/architecture.yaml), and its first endpoint that needs
them all:

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/11-microservices.svg" alt="crm-api calling crm-db, prediction (2 s, retried) and llm-gateway (90 s, not retried), rag calling the gateway, each with a fallback; beside it, the circuit breaker's closed, open and half-open states" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
            GET /customers/C0754/insight
                        │
                   ┌────▼────┐   reads    ┌────────┐
                   │ crm-api │ ─────────▶ │ crm-db │
                   │  :8100  │            └────────┘
                   └─┬─────┬─┘
     POST /predict   │     │   POST /v1/messages
          2 s ┌──────▼─┐ ┌─▼───────────┐ 90 s       ┌──────────────┐
              │predic- │ │ llm-gateway │ ─────────▶ │ Claude/Ollama│
              │tion    │ │    :8103    │    45 s    └──────────────┘
              │ :8101  │ └─▲───────────┘
              └────────┘   │ POST /v1/messages, 50 s
                     ┌─────┴─┐
                     │  rag  │  POST /search, POST /ask
                     │ :8102 │
                     └───────┘
```

</details>

Every arrow has a **timeout** and a **fallback**, copied from `architecture.yaml`. That is the
whole module: what happens on each arrow when the other side is slow, broken or gone.
