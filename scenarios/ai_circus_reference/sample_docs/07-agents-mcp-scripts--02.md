# 07 — Agents and MCP with scripts - Why this matters

Source: AI Open Training, module 07-agents-mcp-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/README.md

Agents turn a model from something that answers into something that **does**: looks up records,
creates tasks, writes notes. That power needs structure. Use a fixed workflow when you know the
steps, an agent only when you do not, give it narrow tools, and keep a human in the loop for
anything that changes data.

**MCP** (Model Context Protocol) is the standard plug between tools and AI applications. Write
your tools once as an MCP server, and Claude Code, Claude Desktop, Open WebUI, LibreChat or your
own agent can all use them.
