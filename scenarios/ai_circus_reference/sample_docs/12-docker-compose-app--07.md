# 12 — A full app with Docker Compose - Lab

Source: AI Open Training, module 12-docker-compose-app (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/README.md

async def main():
    async with streamable_http_client("http://crm-mcp:8001/mcp") as (read, write, *_):
        async with ClientSession(read, write) as s:
            await s.initialize()
            print([t.name for t in (await s.list_tools()).tools])
            r = await s.call_tool("get_account", {"customer_id": "C0754"})
            print(r.content[0].text[:120])

asyncio.run(main())
PY
```

```text
['search_customers', 'get_account', 'list_tasks', 'search_knowledge_base', 'create_task']
{"customer_id": "C0754", "name": "Novabase Analytics", "plan": "business", "seats": 22, "mrr_eur": 606.1, …
```

Module 07's tools, now over HTTP: `get_account` called crm-api, which called prediction.

### Step 6 — The chat app

Only if you have the memory (see the profile table above):

```bash
make up-all
```

```text
✓ http://localhost:8080 and http://chat.localhost:8080
```

Open <http://chat.localhost:8080>. There is no sign-in (one user on your laptop). The model list has
the gateway's two aliases, `default` and `fast`. In the tools menu next to the message box, turn
on **Acme CRM** and ask *What is the churn risk of customer C0754?* With the fake provider the
answer shows what the gateway received:

```text
[fake model] This answer is a placeholder: … The prompt began: What is the churn risk of customer C0754?… Tools offered: crm_search_customers, crm_get_account, crm_list_tasks, crm_search_knowledge_base, crm_create_task.
```

That is the wiring, proved without a key: Open WebUI read the tools from `crm-mcp` and offered them
to the model through the gateway. With a real model (Claude or a tool-capable Ollama model), the
model calls `crm_get_account`, Open WebUI runs it on the MCP server, and the answer cites the 80%
and the reasons. The gateway logs each round under the client `chat`.

### Step 7 — What it costs

```bash
make stats
```

```text
NAME                        MEM USAGE / LIMIT
crm-copilot-chat-1          888MiB / 1.5GiB
crm-copilot-course-mcp-1    62MiB / 192MiB
crm-copilot-crm-api-1       73MiB / 256MiB
crm-copilot-crm-mcp-1       67MiB / 192MiB
crm-copilot-llm-gateway-1   105MiB / 256MiB
crm-copilot-postgres-1      36MiB / 256MiB
crm-copilot-prediction-1    288MiB / 512MiB
crm-copilot-proxy-1         44MiB / 64MiB
crm-copilot-qdrant-1        76MiB / 512MiB
crm-copilot-rag-1           374MiB / 768MiB
crm-copilot-web-1           56MiB / 192MiB
```

About 450 MB for core, 700 MB more for `ai` (most of it the embedding model in `rag`) and 900 MB
more for the chat. Every container has a `mem_limit`: one leaking service is killed and restarted
instead of taking your laptop with it.

### Step 8 — Tests, and clean up

```bash
make check
```

```text
23 passed · coverage 99%
✓ check complete
```

The tests need no Docker. `test_compose.py` reads `compose.yaml` and checks the promises of this
module: no secret written in it, only the proxy publishes a port, every image pinned or built here,
every service with a health check and a memory limit, jobs gate their services, crm-api does not
wait for its AI dependencies, the profiles, and only the gateway gets the key. The web app and the
MCP tools are tested against fakes, like module 11.

```bash
make down    # stop; the data stays in the volumes
make clean   # also delete the volumes: the next make up seeds, trains and indexes again
```
