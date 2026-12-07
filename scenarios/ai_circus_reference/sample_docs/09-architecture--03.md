# 09 — Architecture: from scripts to a system - Concepts

Source: AI Open Training, module 09-architecture (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/README.md

### From scripts to services

Each script from Level 1 becomes part of a service, or a job that belongs to one:

| Module | Script | Becomes | Built in |
|---|---|---|---|
| 03 | Data pipeline (bronze → silver → gold) | `seed` job of `crm-api` | 10, 13 |
| 04 | Churn model and SHAP | `prediction` service + `train` job | 11 |
| 05 | LLM client, account summary | `llm-gateway` + `crm-api`'s insight | 10, 11 |
| 06 | RAG | `rag` service + `index` job | 11 |
| 07 | MCP servers | `crm-mcp`, `course-mcp` services | 12 |
| 08 | Evals | A step of the CI pipeline | 15 |

### Layers

```text
edge     proxy                              the single door from outside
apps     web · chat · crm-mcp · course-mcp  what people and agents use
domain   crm-api                            business data and rules
ai       prediction · rag · llm-gateway     models, retrieval and the LLM door
state    crm-db · vectors · models          owned by exactly one service each
```

A call may go **down** a layer or stay in it, never up. If `prediction` called `crm-api`, the two
would depend on each other: neither could change, start or fail alone.

Here is the whole design at a glance. Every grey arrow is a call; the yellow path is one request
(the *insight* flow you will walk in step 4), numbered hop by hop. The figure is generated from
[`architecture.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/architecture.yaml), so it changes when the design does.

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/09-architecture.svg" alt="The CRM Copilot by layer: edge, apps, domain, ai and state, with the insight flow lit from the account manager through proxy, web, crm-api, the database, prediction and the LLM gateway to the model provider" width="100%"></p>

### Boundaries and state

- **One owner per store.** Only `crm-api` touches `crm-db`. Anyone else who needs a customer calls
  `crm-api`. The owner can then change its tables without breaking anyone.
- **Stateless services.** A service that owns no store can be restarted, or run three times behind
  a load balancer, without losing anything. State lives in the stores, outside the process.

### Monolith or microservices?

| | Modular monolith | Microservices |
|---|---|---|
| Deploy | One unit | Each service alone |
| A call between parts | A function call: fast, never lost | A network call: slow sometimes, fails sometimes |
| Scale and fail | Together | Separately |
| Good for | Small teams, one product, early days | Parts with different owners, dependencies or load |

There is no free option. [ADR 0001](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/docs/adr/0001-service-split.md) records why this course
splits, and admits when the monolith would win.

### Sync or async?

- **Sync (HTTP):** the caller waits for the answer. Right when a person is waiting: the insight
  page. Every sync call needs a **timeout**, and the inner call must give up before the outer one,
  or the work is wasted.
- **Async (queue or schedule):** the caller drops a message or a job runs on a timer, and nobody
  waits. Right for work that can happen later: nightly re-scoring, re-indexing (module 13).

### Gateways

A gateway is the single door to something. The **proxy** is the door from outside: one address,
TLS, routing. The **LLM gateway** is the door to the model provider: the only service with the
keys, a token budget, one log of every call. Read [ADR 0002](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/docs/adr/0002-llm-gateway.md).

### The runtime ladder

The design stays the same on every rung. Only how it runs changes:
