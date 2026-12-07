# 02 — Working with a coding agent - Concepts

Source: AI Open Training, module 02-coding-agents (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/02-coding-agents/README.md

| Mechanism | What it is | In this lab |
|---|---|---|
| `AGENTS.md` / `CLAUDE.md` | Standing instructions loaded every session | Commands, architecture rules, workflow, "never" list |
| **Skills** | A folder with a `SKILL.md`, loaded only when relevant | `add-cli-command`: the house recipe for new commands |
| **Hooks** | Scripts that run on agent events (before or after a tool call…) | Format every edited Python file automatically |
| **Permissions** | allow / ask / deny rules | Gate commands allowed, secrets denied |
| **MCP servers** | Extra tools and data the agent can use | Module 07: you write one over the CRM |
