# 12 — A full app with Docker Compose - Why this matters

Source: AI Open Training, module 12-docker-compose-app (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/README.md

Compose is where a set of services becomes an application anyone can start. It is the bridge between your laptop and Kubernetes, and for many internal tools it is all the infrastructure they ever need.

Module 11 ran four processes with a shell script, on your Python, with files for storage. This
module runs the complete design of [module 09](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/lab/architecture.yaml), every
box, each in its own container:

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/12-docker-compose-app.svg" alt="Three host names reach the Caddy proxy, the only published port; on the private network, every service of the design, its volumes and the seed, train and index jobs, coloured by Compose profile" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
                          http://localhost:8080   http://chat.localhost:8080   http://api.localhost:8080
                                       └───────────────────┬──────────────────────────┘
edge                                                   [ proxy ]  Caddy, the only published port
                                         ┌─────────────────┼───────────────────┐
apps                                  [ web ]           [ chat ]  Open WebUI   │
                                         │              │      └── MCP ──┐     │
                                         │              │      [ crm-mcp ] [ course-mcp ]
domain                                [ crm-api ] ◀─────┼──────────┘           │
                                       │    │   └──────────────┐               │
ai                          [ prediction ] [ llm-gateway ] ◀── [ rag ] ◀───────┘
state              (postgres)   (models)        │            (qdrant)
jobs                 seed        train          ▼             index
                                          Claude / Ollama / fake
```

</details>

Two things change inside the services, and nothing else:

- `crm-api` keeps its data in **Postgres** instead of a SQLite file. Module 10's
  [`db.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/lab/src/crm_api/db.py) already speaks both; one environment
  variable, `CRM_API_DB_URL`, picks it.
- `rag` keeps its vectors in **Qdrant**, a vector database, instead of `.npy` files.
  `RAG_QDRANT_URL` picks it ([`vectors.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/services/rag/src/rag_service/vectors.py)).

New in this module: `web` (the pages), the two MCP servers of module 07 as services, the chat app,
and the proxy.
