# 07 — Agents and MCP with scripts - Concepts

Source: AI Open Training, module 07-agents-mcp-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/README.md

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/07-agents-mcp-scripts.svg" alt="The agent loop with guardrails in code (allow-list, human approval, step limit, audit log) and the crm-mcp server serving the same tools to Claude Code, the lab's agent and Open WebUI" width="100%"></p>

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

The tools in [`crm_tools.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/lab/src/crm_agent/crm_tools.py) are plain Python functions. The MCP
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

A prompt saying "always ask before creating tasks" is a wish. In [`agent.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/lab/src/crm_agent/agent.py)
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
