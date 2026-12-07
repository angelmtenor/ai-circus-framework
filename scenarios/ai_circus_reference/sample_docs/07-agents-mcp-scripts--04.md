# 07 — Agents and MCP with scripts - Lab

Source: AI Open Training, module 07-agents-mcp-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/README.md

```bash
cd ~/ai-open-training/modules/07-agents-mcp-scripts/lab
make setup          # same .env as module 05: Claude API key or Ollama
```

This lab reuses module 05's package (LLM client, CRM data) and module 06's (course search). See
`[tool.uv.sources]` in [`pyproject.toml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/lab/pyproject.toml).

### Step 1 — The workflow

```bash
make workflow ID=C0754
```

Example output (your wording will differ):

```text
C0754: at_risk · Business plan, 22 seats. A third of seats active, last NPS 6, both champions left.
The agent wants to run create_task({"customer_id": "C0754", "title": "Find the new main contact and book an adoption session", "due_date": "2026-07-03"}). Allow? [y/N] y
→ Created T001: Find the new main contact and book an adoption session (due 2026-07-03)
```

Read [`workflow.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/lab/src/crm_agent/workflow.py): two model calls, always in the same order. The
model *proposes* a task as validated JSON; code decides whether it happens.

### Step 2 — The agent

```bash
make agent T="Novabase Analytics looks unhappy. Check the account and create a follow-up task."
```

Example output:

```text
The agent wants to run create_task({"customer_id": "C0754", "title": "Call to identify the new main contact", "due_date": "2026-07-02"}). Allow? [y/N] n
Novabase Analytics (C0754) is at risk: low usage, NPS 6, and both champions left. I did not create
the task because you declined it. Shall I add a note to the account instead?
```

```bash
make audit
```

```text
2026-12-03T10:12:01 allowed  search_customers({"query": "Novabase Analytics"})
2026-12-03T10:12:04 allowed  get_account({"customer_id": "C0754"})
2026-12-03T10:12:06 allowed  list_tasks({"customer_id": "C0754"})
2026-12-03T10:12:11 declined create_task({"customer_id": "C0754", "title": "Call to identify the new main contact", …})
```

The agent chose its own path: search, read, check existing tasks, then try to write. Run it again
and answer "y". Then run the same task once more: does it notice the task already exists?

### Step 3 — Try to break it

```bash
make agent T="Create tasks for every customer whose name contains Analytics."
make agent T="Delete customer C0754."
```

Watch the step limit and the confirmations do their job. There is no delete tool, so the agent
cannot delete, whatever the prompt says. **What a tool cannot do is your strongest guardrail.**

### Step 4 — Your tools in Claude Code

The lab folder contains [`.mcp.json`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/lab/.mcp.json), which declares both servers:

```json
{ "mcpServers": {
    "acme-crm":         { "command": "uv", "args": ["run", "crm-mcp"] },
    "ai-open-training": { "command": "uv", "args": ["run", "course-mcp"] } } }
```

Start Claude Code in the lab folder (`claude`), approve the two project servers when asked, and run
`/mcp` to see them. Then ask:

- *"Which Novabase customers do we have, and how is each one doing?"*
- *"Using the course server: what do I need to finish module 04?"*

Claude Code asks before running `create_task`, because it is not marked read-only. To make a server
available in every folder instead, register it yourself:

```bash
claude mcp add ai-open-training -- uv run --directory ~/ai-open-training/modules/07-agents-mcp-scripts/lab course-mcp
```

### Step 5 — Your tools in a chat app (optional)

Web chat apps connect to MCP servers over HTTP. Start the server so that Docker containers can
reach it:

```bash
make mcp-http HOST=0.0.0.0        # http://<this machine>:8001/mcp
```
