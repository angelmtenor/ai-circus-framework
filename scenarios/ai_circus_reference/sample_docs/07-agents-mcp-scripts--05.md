# 07 — Agents and MCP with scripts - Lab

Source: AI Open Training, module 07-agents-mcp-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/07-agents-mcp-scripts/README.md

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
