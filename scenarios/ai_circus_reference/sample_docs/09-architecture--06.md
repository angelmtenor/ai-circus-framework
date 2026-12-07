# 09 — Architecture: from scripts to a system - Lab

Source: AI Open Training, module 09-architecture (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/README.md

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

Read the three ADRs in [`docs/adr/`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/docs/adr): [service split](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/docs/adr/0001-service-split.md),
[LLM gateway](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/docs/adr/0002-llm-gateway.md) and [where state lives](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/docs/adr/0003-where-state-lives.md).
Each one fits on a screen.

Now write **ADR 0004** with [the template](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/docs/adr/0000-template.md). Pick one open question:
