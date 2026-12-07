# 09 — Architecture: from scripts to a system - Lab

Source: AI Open Training, module 09-architecture (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/README.md

```bash
cd ~/ai-open-training/modules/09-architecture/lab
make setup
```

No API key, no Docker: this lab is about the design.

### Step 1 — Read the design

Open [`architecture.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/architecture.yaml): layers, people, stores, services (each with its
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
[ADR 0001](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/docs/adr/0001-service-split.md).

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

It writes [`docs/architecture.md`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/docs/architecture.md): a context diagram, the container
diagram below, a table of services and a sequence diagram per flow. Open it on GitHub, or in VS Code
with a Mermaid preview extension. The diagram below is generated too, and a test fails if it is
out of date.

<!-- BEGIN generated: containers -->
