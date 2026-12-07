# 07 — Agents and MCP with scripts - Challenges

Source: AI Open Training, module 07-agents-mcp-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/README.md

1. **Plan first.** Ask the agent to write a numbered plan before its first tool call. Is it more
   reliable on the "every Analytics customer" task?
2. **Idempotency.** Make `create_task` refuse a task with the same customer and title. Why does
   this matter more for agents than for humans?
3. **A budget.** Stop the agent when the total tokens of a run exceed a limit you choose, and
   record the cost in the audit log.
4. **A second client.** Connect `course-mcp` to another MCP client (Claude Desktop, Open WebUI or
   LibreChat) and compare how each one shows tool calls and approvals.
