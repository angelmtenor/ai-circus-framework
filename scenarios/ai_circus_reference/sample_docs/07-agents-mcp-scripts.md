<!-- AI Open Training, module 07-agents-mcp-scripts (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/07-agents-mcp-scripts/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/07-agents-mcp-scripts.html -->

# 07 — Agents and MCP with scripts

> **Goal:** let the CRM Copilot act through tools, first as a fixed workflow and then as an agent
> with guardrails, and publish those tools as MCP servers that any client can use.
>
> **Level 1 (AI with scripts) · Rung 1 (scripts) · ~4 h · Skills Map 1.3, 3.4**

## Why this matters

Agents turn a model from something that answers into something that **does**: looks up records,
creates tasks, writes notes. That power needs structure. Use a fixed workflow when you know the
steps, an agent only when you do not, give it narrow tools, and keep a human in the loop for
anything that changes data.

**MCP** (Model Context Protocol) is the standard plug between tools and AI applications. Write
your tools once as an MCP server, and Claude Code, Claude Desktop, Open WebUI, LibreChat or your
own agent can all use them.

## Concepts

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/07-agents-mcp-scripts.svg" alt="The agent loop with guardrails in code (allow-list, human approval, step limit, audit log) and the crm-mcp server serving the same tools to Claude Code, the lab's agent and Open WebUI" width="100%"></p>

### Workflow or agent?

```text
WORKFLOW (steps fixed in code)                  AGENT (the model chooses the next step)
brief → summary → if at risk: draft a task      task ─► model ─► tool? ─► run it ─► model ─► … ─► answer
      → human confirms → create it                         ▲ allow-list · confirmation · step limit · audit log
```

| | Workflow | Agent |
|---|---|---|
| Who decides the steps | Your code | The model, at run time |
| Cost and speed | Fixed: 2 model calls here | Variable: 2 to `max_steps` calls |
| Testing | Easy: same path every time | Harder: test the guardrails, not the path |
| Use it when | The steps are known (most business processes) | Open questions, many possible paths |

Start with a workflow. Move to an agent when the list of `if`s gets unmanageable.

### Tools are functions with good docstrings

The tools in [`crm_tools.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/07-agents-mcp-scripts/lab/src/crm_agent/crm_tools.py) are plain Python functions. The MCP
SDK turns each signature into a JSON schema, and each **docstring becomes the description the
model reads**. A vague docstring gives a confused agent.

| Read tools (safe to run) | Write tools (change something) |
|---|---|
| `search_customers(query)` | `create_task(customer_id, title, due_date)` |
| `get_account(customer_id)` | `add_note(customer_id, text)` |
| `list_tasks(customer_id)` | |

Write tools **validate their input** (is the customer active? is the date a date?) and return an
error message the model can read and fix, instead of crashing. Writes go to the lab's `output/`
folder: the CRM data itself is never modified.

### Guardrails live in code

A prompt saying "always ask before creating tasks" is a wish. In [`agent.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/07-agents-mcp-scripts/lab/src/crm_agent/agent.py)
the rules are code:

1. **Allow-list.** Only tools the MCP server publishes exist. Anything else is blocked.
2. **Confirmation.** A tool not marked read-only needs a human "y" first. A "no" goes back to the
   model as a result: *"The user declined this action. Do not retry it."*
3. **Step limit.** At most 8 model calls, then the agent stops and says so.
4. **Audit log.** Every tool call, its arguments and the decision (allowed, declined, blocked) is
   appended to `output/audit.jsonl`.

### MCP: one server, many clients

```text
                         ┌─► Claude Code / Claude Desktop   (stdio: the client starts the server process)
crm_tools.py ─► crm-mcp ─┼─► your agent in this lab         (in-process)
                         └─► Open WebUI, LibreChat          (streamable HTTP: http://host:8001/mcp)
```

Each tool is published with a **read-only mark** (`read_only_hint`). Clients use it to decide what
needs approval, and so does this lab's agent. The agent has no tool list of its own: it asks the
MCP server.

A second server, **course-mcp**, makes this course searchable: `search_course` (keyword search from
module 06) and `read_module`. Plug it into your coding agent and ask it about the training.

## Lab

```bash
cd ~/ai-open-training/modules/07-agents-mcp-scripts/lab
make setup          # same .env as module 05: Claude API key or Ollama
```

This lab reuses module 05's package (LLM client, CRM data) and module 06's (course search). See
`[tool.uv.sources]` in [`pyproject.toml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/07-agents-mcp-scripts/lab/pyproject.toml).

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

Read [`workflow.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/07-agents-mcp-scripts/lab/src/crm_agent/workflow.py): two model calls, always in the same order. The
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

The lab folder contains [`.mcp.json`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/07-agents-mcp-scripts/lab/.mcp.json), which declares both servers:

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

- **Open WebUI** (v0.6.31 or later): *Admin settings → External Tools → + (Add Server)*, type
  **MCP (Streamable HTTP)**, URL `http://host.docker.internal:8001/mcp`.
- **LibreChat**: in `librechat.yaml`, then restart it:

  ```yaml
  mcpServers:
    acme-crm:
      type: streamable-http
      url: http://host.docker.internal:8001/mcp
  ```

> **Security.** `HOST=0.0.0.0` accepts connections from your whole network, and this server has
> no authentication. Use it only on your own machine for this exercise. Module 12 runs Open WebUI
> and the MCP server together in one Docker Compose stack, and module 15 adds authentication.

### Step 6 — Tests

```bash
make check
```

The tests script the model's replies, so they can prove the guardrails: a read runs without
asking, a declined write never happens, an unknown tool is blocked, and the loop stops at the step
limit. They also check that the MCP server marks exactly the write tools as not read-only.

## Challenges

1. **Plan first.** Ask the agent to write a numbered plan before its first tool call. Is it more
   reliable on the "every Analytics customer" task?
2. **Idempotency.** Make `create_task` refuse a task with the same customer and title. Why does
   this matter more for agents than for humans?
3. **A budget.** Stop the agent when the total tokens of a run exceed a limit you choose, and
   record the cost in the audit log.
4. **A second client.** Connect `course-mcp` to another MCP client (Claude Desktop, Open WebUI or
   LibreChat) and compare how each one shows tool calls and approvals.

## Done when…

- [ ] The workflow and the agent both create a follow-up task, and you can say when each is the better choice
- [ ] No write happens without your confirmation, and every tool call is in the audit log
- [ ] You tried to make the agent do something it should not, and a guardrail stopped it
- [ ] Claude Code (or another client) used your CRM and course MCP servers
- [ ] `make check` is green

## Going further

- [Anthropic: Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)
- [Model Context Protocol](https://modelcontextprotocol.io/) · [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) · [FastMCP](https://gofastmcp.com/), a higher-level framework for MCP servers
- [AG-UI](https://docs.ag-ui.com/) (a protocol that streams an agent's state and tool calls to a web page) and [CopilotKit](https://www.copilotkit.ai/), which implements it
- The wider tool landscape (agent frameworks, gateways, evaluation, voice, local models): [ai-circus landscape](https://github.com/angelmtenor/ai-circus/blob/main/reference/landscape.md#tool-landscape)
- [Claude Code: MCP](https://code.claude.com/docs/en/mcp)
- [Open WebUI: MCP](https://docs.openwebui.com/features/extensibility/mcp) · [LibreChat: MCP servers](https://www.librechat.ai/docs/configuration/librechat_yaml/object_structure/mcp_servers)
