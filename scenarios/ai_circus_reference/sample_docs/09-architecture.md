<!-- AI Open Training, module 09-architecture (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/09-architecture.html -->

# 09 — Architecture: from scripts to a system

> **Goal:** design the CRM Copilot as a system before turning the scripts into services: check the
> design with rules, draw it as code, and record the decisions.
>
> **Level 2 (Services and architecture) · Rung 1 (scripts), 2 (local microservices), 3 (Docker Compose), 4 (Kubernetes) · ~3 h · Skills Map 2.3, 4.3**

## Why this matters

Up to now each capability was a script. A product needs **boundaries**: what owns the data, what
holds no state, what talks to what, and what happens when a part fails. These choices are cheap to
make on paper and expensive to change in code.

Writing them down also lets people and coding agents follow them. In this module the design is a
YAML file that a program checks, so a broken rule fails like a broken test.

## Concepts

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
[`architecture.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/architecture.yaml), so it changes when the design does.

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/09-architecture.svg" alt="The CRM Copilot by layer: edge, apps, domain, ai and state, with the insight flow lit from the account manager through proxy, web, crm-api, the database, prediction and the LLM gateway to the model provider" width="100%"></p>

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

There is no free option. [ADR 0001](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/docs/adr/0001-service-split.md) records why this course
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
keys, a token budget, one log of every call. Read [ADR 0002](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/docs/adr/0002-llm-gateway.md).

### The runtime ladder

The design stays the same on every rung. Only how it runs changes:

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
- **Rules as code:** each rule in [`rules.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/src/crm_arch/rules.py) is a small function. A
  design change that breaks one fails `make design`, in CI too. These are sometimes called
  *architecture fitness functions*.

## Lab

```bash
cd ~/ai-open-training/modules/09-architecture/lab
make setup
```

No API key, no Docker: this lab is about the design.

### Step 1 — Read the design

Open [`architecture.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/architecture.yaml): layers, people, stores, services (each with its
calls, timeouts and fallbacks) and three flows. Then:

```bash
make show
```

```text
proxy        edge    stateless       calls: web, chat
web          apps    stateless       calls: crm-api, rag
chat         apps    stateless       calls: llm-gateway, crm-mcp, course-mcp
crm-mcp      apps    stateless       calls: crm-api, rag
course-mcp   apps    stateless       calls: rag
crm-api      domain  owns crm-db     calls: prediction, llm-gateway
prediction   ai      owns models     calls: —
rag          ai      owns vectors    calls: llm-gateway
llm-gateway  ai      stateless       calls: llm-provider
```

Pick two services and say why they are separate. Check your answer against
[ADR 0001](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/docs/adr/0001-service-split.md).

### Step 2 — Check it against the rules

```bash
make design
```

```text
✓ Every layer, call target and store exists.
✓ Calls go down a layer or stay in it, never up.
✓ No service ends up calling itself through others.
✓ Each store is used directly by exactly one service; everyone else goes through its API.
✓ Each external system is called by exactly one service, the only one holding its keys.
✓ Every service has a health check, so a runtime can tell when it is ready or stuck.
✓ Every step of every flow is a declared call, a store the service owns, or a person using a service.
✓ Inside a flow, each call gives up before the call that is waiting for it.

✓ the design follows every rule
```

Now break it. In `architecture.yaml`, let `rag` read the CRM database directly: change its
`stores: [vectors]` to `stores: [vectors, crm-db]`.

```text
✗ Each store is used directly by exactly one service; everyone else goes through its API.
    crm-db is used by crm-api, rag: pick one owner, the others call its API
```

Undo it. Then make `crm-api` wait 150 s for the LLM gateway (`timeout: 90` → `150`):

```text
✗ Inside a flow, each call gives up before the call that is waiting for it.
    insight: crm-api → llm-gateway waits 150 s, but web → crm-api gives up after 120 s: the work is wasted
```

Undo it too. Try one more on your own: let `prediction` call `crm-api`. Which two rules fail?

### Step 3 — Draw it

```bash
make diagram
```

It writes [`docs/architecture.md`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/docs/architecture.md): a context diagram, the container
diagram below, a table of services and a sequence diagram per flow. Open it on GitHub, or in VS Code
with a Mermaid preview extension. The diagram below is generated too, and a test fails if it is
out of date.

<!-- BEGIN generated: containers -->

```mermaid
flowchart TB
  account_manager(["account-manager"])
  subgraph layer_edge["edge — The single door from outside"]
    proxy["proxy<br/>Caddy"]
  end
  subgraph layer_apps["apps — What people and agents use"]
    web["web<br/>FastAPI + HTML"]
    chat["chat<br/>Open WebUI or LibreChat"]
    crm_mcp["crm-mcp<br/>MCP server (Python)"]
    course_mcp["course-mcp<br/>MCP server (Python)"]
  end
  subgraph layer_domain["domain — Business data and rules"]
    crm_api["crm-api<br/>FastAPI"]
  end
  subgraph layer_ai["ai — Models, retrieval and the LLM door"]
    prediction["prediction<br/>FastAPI + LightGBM"]
    rag["rag<br/>FastAPI + fastembed"]
    llm_gateway["llm-gateway<br/>FastAPI"]
  end
  subgraph layer_state["state"]
    crm_db[("crm-db<br/>Postgres")]
    vectors[("vectors<br/>Qdrant")]
    models[("models<br/>Object storage")]
  end
  llm_provider["llm-provider"]:::external
  account_manager --> proxy
  proxy -->|150 s| web
  proxy -->|300 s| chat
  web -->|120 s| crm_api
  web -->|60 s| rag
  chat -->|60 s| llm_gateway
  chat -->|30 s| crm_mcp
  chat -->|30 s| course_mcp
  crm_mcp -->|20 s| crm_api
  crm_mcp -->|20 s| rag
  course_mcp -->|20 s| rag
  crm_api -->|2 s| prediction
  crm_api -->|90 s| llm_gateway
  crm_api -.->|owns| crm_db
  prediction -.->|owns| models
  rag -->|50 s| llm_gateway
  rag -.->|owns| vectors
  llm_gateway -->|45 s| llm_provider
  classDef external stroke-dasharray: 5 5
```

<!-- END generated: containers -->

### Step 4 — Walk one request

```bash
make walk F=insight
```

```text
insight: Why is Novabase Analytics at risk? Draft an email.

 1. account-manager → proxy                   —  opens the customer page
 2.   proxy → web                         150 s  GET /customers/C0754
 3.     web → crm-api                     120 s  GET /customers/C0754/insight
 4.       crm-api → crm-db                    —  read the account and its latest features
 5.       crm-api → prediction              2 s  POST /predict — risk 83% and SHAP reasons
 6.       crm-api → llm-gateway            90 s  POST /v1/messages — summary and email draft
 7.         llm-gateway → llm-provider     45 s  the model call

Longest wait before an error: 150 s (the timeout of proxy → web).

If one part is down:
  proxy          the request fails
  web            the request fails
  crm-api        the request fails
  crm-db         the request fails
  prediction     degraded: the rule-based health score from module 01
  llm-gateway    degraded: show the risk and reasons without a written summary
  llm-provider   degraded: show the risk and reasons without a written summary
```

Read it out loud, hop by hop, as if to a colleague. Then answer:

- Which parts can fail without failing the page, and why? (Look for `fallback` in the YAML.)
- `prediction` gets only 2 s, the LLM gets 90 s. Why so different?
- Run `make walk F=follow-up`. Here, if the LLM is down, the request fails. Is that acceptable for
  a chat? What could the chat show instead?

### Step 5 — Read the decisions, write your own

Read the three ADRs in [`docs/adr/`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/docs/adr): [service split](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/docs/adr/0001-service-split.md),
[LLM gateway](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/docs/adr/0002-llm-gateway.md) and [where state lives](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/docs/adr/0003-where-state-lives.md).
Each one fits on a screen.

Now write **ADR 0004** with [the template](https://github.com/angelmtenor/ai-open-training/blob/main/modules/09-architecture/lab/docs/adr/0000-template.md). Pick one open question:

- **Nightly scoring.** Should churn risk be computed on demand (as in the insight flow) or for every
  customer each night and stored? Think about cost, freshness and what happens when `prediction`
  is down.
- **Where the agent runs.** In the chat app, as now, or as a service of our own with the
  guardrails from module 07?

Give at least two options, choose one, and write what would make you change your mind. If your
decision changes the design, change `architecture.yaml` too and run `make design diagram`.

### Step 6 — Ask your coding agent for a review

Start your coding agent in the lab folder and ask:

```text
Review architecture.yaml against the ADRs in docs/adr. List every place where the design
breaks an ADR, misses a health check, timeout or fallback, or leaves a store or secret without
one clear owner. For each finding, say which file and line, and why it matters. Do not edit files.
```

Judge each finding: right, wrong, or a matter of taste? An agent review is a second opinion, not a
verdict. Fix one real finding, then run `make design`.

### Step 7 — Tests

```bash
make check
```

The tests break a copy of the design in each way the rules know, and check that each rule catches
it. One test fails if `docs/architecture.md` or the diagram in this README is out of date.

## Challenges

1. **Argue the opposite.** Write `architecture-monolith.yaml`: one `copilot` service that owns
   every store, plus the proxy and chat. Check it with `uv run crm-arch --file
   architecture-monolith.yaml check`. Which rules still matter? Write the ADR that would choose it.
2. **An async path.** Add a `scheduler` and a nightly flow that re-scores every customer and
   stores the risk. Which store does the risk live in, and who owns it?
3. **Cost per 1,000 insights.** Using module 05's token numbers, estimate what 1,000 insight
   requests cost with Opus and with Haiku. Add the estimate to the insight flow as a note.
4. **A new rule.** Write a rule that every call from `domain` to `ai` has a fallback, with a test
   that breaks it.

## Done when…

- [ ] `make design` passes, and you made it fail on purpose at least twice
- [ ] `docs/architecture.md` is generated and you can explain each arrow
- [ ] You walked the insight flow and can say what happens when each part is down
- [ ] Your ADR 0004 is written and committed
- [ ] You can explain the design in 5 minutes to someone non-technical
- [ ] `make check` is green

## Going further

- [The C4 model for diagrams](https://c4model.com/)
- [Architecture Decision Records](https://adr.github.io/)
- [The Twelve-Factor App](https://12factor.net/)
- [Mermaid](https://mermaid.js.org/) · [Building Evolutionary Architectures (fitness functions)](https://www.thoughtworks.com/insights/books/building-evolutionary-architectures-second-edition)
- [AI Open Framework](https://github.com/angelmtenor/ai-circus-framework): a larger reference architecture with ADRs
