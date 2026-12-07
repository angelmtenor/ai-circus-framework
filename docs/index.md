---
title: Home
hide:
  - navigation
---

<figure class="tron-pitch">
  <video controls preload="metadata" playsinline poster="media/ai-open-framework-tron-pitch.webp" aria-label="AI Open Platform pitch video">
    <source src="media/ai-open-framework-tron-pitch.mp4" type="video/mp4">
    Your browser cannot play this video: <a href="media/ai-open-framework-tron-pitch.mp4">download the MP4</a>.
  </video>
  <figcaption><b>▶ The 3-minute pitch</b> — data layer → ML, deep learning &amp; GenAI consumption → AI gateway, governance &amp; traceability. Every frame is the real app.</figcaption>
</figure>

# AI Open Platform

<p class="tron-lede"><b>An open reference architecture for governed AI — a running platform you can start on a laptop.</b><br>
Turn a dataset and a YAML file into a live, explained, multi-tenant AI product demo: tabular ML · deep learning ·
agentic RAG &amp; GraphRAG · assisted forms · voice · a governed data platform — behind a real login, on Kubernetes.</p>

> **About the name.** Part of the AI Open family: Platform, Training, Toolkit and Starter.
> The family was first called AI Circus, a nod to Monty Python's Flying Circus, so the
> repository paths and the `ai-circus` package keep that name.

The AI Open family: [AI Open Training](https://angelmtenor.github.io/ai-open-training/) (the course) ·
[AI Open Toolkit](https://angelmtenor.github.io/ai-circus/) (a compact reference backend and the tool landscape) ·
[AI Open Starter](https://angelmtenor.github.io/ai-circus-template/) (the project template every service comes from).

A scalable, multi-tenant microservices platform for building and demoing data-science and GenAI **scenarios**. A
scenario is product content, not code: one `scenario.yaml` picks the data, the model, the chat and — optionally — a
**custom dashboard tab** that tells the scenario's story. One service instance per kind serves every scenario of that
kind, every request is checked against the caller's tenant, and every prediction comes with its *why*.

!!! success "v1.0.0 — the first stable release (7 December 2026)"
    From here on, [Semantic Versioning](https://semver.org/) covers the contracts you build on: the `scenario.yaml`
    schema, the MCP catalog, the governance JSON Schemas, the services' public HTTP routes and the documented `make`
    targets. New scenarios and showpiece tabs keep landing in minor releases. What is covered and how releases are cut:
    [Versioning & stability](https://github.com/angelmtenor/ai-circus-framework#versioning--stability); every release:
    the [changelog](https://github.com/angelmtenor/ai-circus-framework/blob/main/CHANGELOG.md).

!!! tip "Learning path"
    New to the stack behind it? [**AI Open Training**](https://angelmtenor.github.io/ai-open-training/) is the companion
    course: a hands-on path from an empty laptop to production AI systems.

## Five kinds of scenario

| Kind | What it is | Served by |
|---|---|---|
| `tabular_ml` | Classification, regression and forecasts on tables, with SHAP for every prediction; free text, business rules, networks and several models per scenario | `prediction` + `assistant` |
| `deep_learning` | NLP and computer vision (fine-tuned transformers, anomaly detection), served with ONNX Runtime | `dl-inference` |
| `conversational_rag` | Agentic RAG and GraphRAG over a tenant's documents, with cited answers | `rag-agent` |
| `assisted_form` | A chat that fills, validates and files a form, reading uploaded documents | `form-agent` |
| `data_product` | A governed open-source data platform: Kafka → bronze → lake → dbt → one governed API | Data Platform tiers |

Adding a scenario is a YAML file plus a `platform-registry` restart — never new UI or service code.

## A dashboard for every story

Every scenario gets the generic tabs (Scenario · Data & BI · ML Predictions · ML Insights) **plus, optionally, a
showpiece tab** — a generic renderer that any scenario can reuse with a few lines of YAML, backed by the real deployed
model: live `/predict` calls, SHAP, and honest out-of-fold scores wherever a tab reveals real outcomes.

<div class="grid cards" markdown>

-   [![Follow the Money: payments replayed hour by hour on a world map](screenshots/aml_money_trail/money-trail-overview.webp)](scenarios/aml_money_trail.md)

    **💸 [Follow the Money](scenarios/aml_money_trail.md)** — ten days of payments at 13 banks replayed hour by hour;
    every account holder scored and explained.

-   [![Enron network with the persons of interest](screenshots/enron_fraud_network/network-overview.webp)](scenarios/enron_fraud_network.md)

    **🕸️ [Enron: Follow the Network](scenarios/enron_fraud_network.md)** — the real e-mail network, path tracing,
    communities and a month-by-month replay.

-   [![Lifeline Globe: shipments as arcs on a rotating globe](screenshots/logistics/globe-overview.webp)](scenarios/logistics.md)

    **🌍 [Lifeline Globe & Dispatch Tower](scenarios/logistics.md)** — a decade of medicine shipments on a globe, and
    ETA isochrones with prediction intervals.

-   [![Watch Wall: six lookout cameras scored live](screenshots/wildfire_smoke_watch/watch-wall.webp)](scenarios/wildfire_smoke_watch.md)

    **🔥 [Wildfire Smoke Watch](scenarios/wildfire_smoke_watch.md)** — held-out lookout cameras scored frame by frame,
    alerts timed against the first plume.

-   [![Titanic Voyage: every passenger aboard an illustrated ship](screenshots/titanic/voyage-model.png)](scenarios/titanic.md)

    **🚢 [Titanic](scenarios/titanic.md)** and **🚩 [Toxic Management](scenarios/toxic_leadership.md)** — two guided
    tutorials: the whole ML workflow, then NLP with word-level SHAP.

-   [![Drought control room: storage forecast against the drought plan](screenshots/water_reservoirs_drought/control-room.webp)](scenarios/water_reservoirs_drought_guide.md)

    **💧 [Reservoirs & Drought Watch](scenarios/water_reservoirs_drought_guide.md)** — 180-day storage forecasts with a
    band, against a drought plan's thresholds.

-   [![Surf HQ: a heatmap of five years of sales and a forecast board](screenshots/surf_retail/surf-hq.webp)](scenarios/surf_retail.md)

    **🏄 [Angel's Surf Co.](scenarios/surf_retail.md)** — a fictional retailer run through the governed data platform,
    from the till to the dashboard.

-   [![Case desk circuit: rules, model and trays](screenshots/prestaciones_sociales/circuit.png)](scenarios/prestaciones_sociales.md)

    **🏛️ [Emergency Social Aid](scenarios/prestaciones_sociales.md)** — rules, a model and a person: the same circuit
    for every application.

</div>

Every scenario with its own chapter is under [**Scenarios**](scenarios/titanic.md); the full catalog (30+ scenarios,
their data sources and showpiece tabs) is in the
[README](https://github.com/angelmtenor/ai-circus-framework#scenario-catalog).

<sub>Demonstrations on public or synthetic data — not medical devices, not supervisory, legal or benefits decisions.
Each scenario's chapter and `scenario.yaml` state its sources and limits.</sub>

## Architecture

The platform is built in **layers**, read bottom-up — infrastructure, data, consumption (AI, BI and GenAI), and the
gateways and governance every request passes — with observability alongside. The map, the guide and the component
reference are all generated from one catalog, so they cannot drift from what runs.

![The platform by layer: gateways and governance at the top, then consumption, data and infrastructure, with observability alongside](architecture/architecture.svg)

1. **Infrastructure.** One Kubernetes cluster (k3s, or k3d on a laptop) runs every workload; an optional GPU node serves
   local models (vLLM) and deep-learning training.
2. **Data.** SeaweedFS, Postgres, Qdrant, Valkey and ClickHouse; the batch jobs that clean datasets, train models and
   index documents; and the optional streaming [Data Platform](data-platform/README.md).
3. **Consumption.** The React app (scenario gallery, generic tabs, showpiece dashboards), predictions with SHAP, the
   chat copilots (data and ML assistant, RAG and GraphRAG, assisted forms, voice) and deep-learning inference.
4. **Gateways and governance.** Traefik, Keycloak (a tenant is a Keycloak Organization), `platform-registry`
   (entitlements, audit trail, AI-BOM), `llm-gateway` (routing, budgets, the policy decision point, the
   [MCP](mcp/README.md) gateway) and the opt-in [governance-ready](governance/README.md) contracts.

Every service validates the caller's token and re-checks the entitlement with `platform-registry` — never trusting what
the UI already filtered — and every model call goes through the gateway. Start with the
[architecture guide](architecture/README.md), then the [components and request flows](architecture/components.md) and
[how each feature works](architecture-details.md). The reasons behind each choice are in the
[architecture decision records](adr/README.md).

## Run it locally

You need Docker, [`k3d`](https://k3d.io/), `kubectl`, `make` and one LLM provider (a free API key, or the bundled local
Ollama). On Windows, set up WSL2 first: [Windows setup](windows-wsl.md).

```bash
git clone https://github.com/angelmtenor/ai-circus-framework && cd ai-circus-framework
make bootstrap      # .env from .env.example: add one LLM provider key
make k3s-all        # cluster -> build -> import -> secrets -> up -> wait
make k3s-pipeline   # required on a fresh cluster: ETL and training for the tabular scenarios
make k3s-verify     # end-to-end checks of the admin and demo tenants
```

Then open **<http://aiopen.localhost>** and sign in as `admin` with the `ADMIN_API_KEY` from `.env`. On a 16 GB
machine, `make k3s-all-lite` leaves out the rarely used pods. Docker Compose is an equivalent path (`make all`). The
full guide — provisioning a fresh Ubuntu machine, every LLM provider, Keycloak, public deployment — is
[Getting started](https://github.com/angelmtenor/ai-circus-framework#getting-started) in the README.

## Where to go next

<div class="grid cards" markdown>

-   :material-sitemap: **[Architecture](architecture/README.md)** — the layers, one request end to end, and how a YAML
    file becomes an app.
-   :material-view-dashboard: **[Scenarios](scenarios/titanic.md)** — each showpiece scenario: the story, the data, the
    model and its limits.
-   :material-scale-balance: **[Decisions (ADRs)](adr/README.md)** — why each part is built the way it is.
-   :material-shield-check: **[Governance](governance/README.md)** — open contracts an AI management system can read:
    policy, audit, telemetry, inventory.
-   :material-connection: **[MCP](mcp/README.md)** — the MCP Lite Stack: doors, a gateway, per-API tokens and a catalog.
-   :material-database: **[Data Platform](data-platform/README.md)** — the open-source, scenario-driven data platform
    tiers.

</div>
