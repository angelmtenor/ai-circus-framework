# 12 — A full app with Docker Compose - Going further

Source: AI Open Training, module 12-docker-compose-app (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/README.md

- [Docker Compose docs](https://docs.docker.com/compose/) · [Startup order](https://docs.docker.com/compose/how-tos/startup-order/) · [Profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Qdrant](https://qdrant.tech/documentation/)
- [Caddy reverse proxy](https://caddyserver.com/docs/quick-starts/reverse-proxy)
- [Open WebUI](https://docs.openwebui.com/) · [LibreChat](https://www.librechat.ai/docs)
- **Choosing a UI.** `web` renders pages on the server (FastAPI and Jinja2): no build step, nothing to learn
  beyond HTML. [Streamlit](https://streamlit.io/) is the fastest way to a data app or a prototype, and a good way
  to learn. For a product, a [React](https://react.dev/) frontend scales better in design, state and performance,
  and with a coding agent it costs little more to build. AI Open Platform's UI is React.
