# 12 — A full app with Docker Compose - Concepts

Source: AI Open Training, module 12-docker-compose-app (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/README.md

[Caddy](https://caddyserver.com/) is the only container with a published port. It routes by host
name ([`Caddyfile`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/lab/Caddyfile)): `localhost` to the web app, `chat.localhost` to the chat,
`api.localhost` to crm-api. Browsers and curl send every `*.localhost` name to your own machine.
Everything else (Postgres, Qdrant, the model service, the gateway) is unreachable from outside the
stack. The port is 8080 because 80 is often taken; change `PROXY_PORT` in `.env`.

### Profiles: run what your laptop can hold

| Command | Profile | Adds | Memory (measured below) |
|---|---|---|---|
| `make up` | core | postgres, crm-api, prediction, web, proxy | about 450 MB |
| `make up-ai` | `ai` | llm-gateway, qdrant, rag, crm-mcp, course-mcp | about 700 MB more |
| `make up-all` | `chat` | Open WebUI (needs the `ai` part) | about 900 MB more |

In core, the insight has no written summary and the knowledge-base box is hidden: the fallbacks
from module 11, now at the scale of a whole profile.

### The chat app, wired to the MCP servers

[Open WebUI](https://docs.openwebui.com/) talks to the LLM gateway through its OpenAI-compatible
door (`/v1/chat/completions`, added in module 11), so the gateway still holds the only key, counts
the chat's tokens under the client name `chat`, and logs every call. Its two tool servers are the
MCP servers of module 07, now as services that call crm-api and rag over HTTP. The chat finds
them by service name, `http://crm-mcp:8001/mcp` and `http://course-mcp:8002/mcp`, configured in
`compose.yaml` (`TOOL_SERVER_CONNECTIONS`).

[LibreChat](https://www.librechat.ai/docs) is the alternative: it also speaks MCP and OpenAI's
format, but needs MongoDB next to it.
