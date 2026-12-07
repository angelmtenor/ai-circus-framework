# 14 — Observability - Lab

Source: AI Open Training, module 14-observability (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/README.md

```bash
cd ~/ai-open-training/modules/14-observability/lab
make setup
make build
```

`make build` rebuilds module 12's images: the services now carry the OpenTelemetry packages
(servicekit depends on them). Memory: module 12's core and `ai` profiles, plus about 1.1 GB for
the Grafana stack.

### Step 0 — Start the stack

```bash
make up
make ps
```

```text
✓ http://localhost:8080 · Grafana: http://grafana.localhost:8080/d/crm-copilot
SERVICE       STATE     STATUS
course-mcp    running   Up 12 seconds (healthy)
crm-api       running   Up 18 seconds (healthy)
…
lgtm          running   Up 27 seconds (healthy)
…
train         exited    Exited (0) 10 seconds ago
web           running   Up 12 seconds (healthy)
```

`train` runs again even if module 12 already trained a model: the model has no drift reference
yet, and `--if-missing` now looks for both files.

```bash
docker compose logs train | tail -1
```

```text
train-1  | {… "msg": "drift reference → /data/models/reference.json"}
```

### Step 1 — One page view, one trace

Open <http://localhost:8080/customers/C0754>, type a question in the knowledge-base box and
press **Ask**. Then find the page view's trace id in the web app's log:

```bash
docker compose logs web | grep -o '"trace_id": "[0-9a-f]*"' | tail -1
```

In Grafana (<http://grafana.localhost:8080>), open **Explore**, choose **Tempo**, and paste the id.
Our run, as a waterfall (some spans left out):

```text
web          GET /customers/{customer_id}                    303.8 ms
web          GET                                             136.9 ms
crm-api      GET /customers/{customer_id}/insight            133.8 ms
crm-api      POST                                            107.8 ms
prediction   POST /predict                                   105.1 ms
crm-api      POST                                              6.6 ms
llm-gateway  POST /v1/messages                                 4.7 ms
web          GET                                              16.8 ms
crm-api      GET /tasks                                       16.1 ms
web          POST                                            144.8 ms
rag          POST /ask                                       142.3 ms
rag          POST                                             84.4 ms
llm-gateway  POST /v1/messages                                 1.9 ms
34 spans, 5 services
```

Read it like a profiler. The page took 304 ms. The insight took 134 ms, of which `prediction`
took 105 ms (LightGBM and SHAP). The knowledge-base answer took 142 ms, mostly embedding the
question in `rag`. The gateway's spans are short because the fake model answers at once. With
Claude they would be the longest bars. The `GET` and `POST` spans without a path are the httpx
calls going out of a service: the gap between a client span and the server span under it is the
network.

The same id is in every log line of that page view, in each service:

```bash
for s in web crm-api prediction llm-gateway rag; do echo -n "$s: "; docker compose logs $s | grep -c <trace-id>; done
```

```text
web: 1
crm-api: 2
prediction: 2
llm-gateway: 4
rag: 1
```

In Grafana, a span's **Logs for this span** button runs that search in Loki for you.

### Step 2 — The dashboard

Make some traffic:

```bash
make traffic N=200
```

```text
200 pages in 9.9s, status codes: {200: 200}
```

Open **Dashboards → CRM Copilot → CRM Copilot** (<http://grafana.localhost:8080/d/crm-copilot>).
It is provisioned from [`crm-copilot.json`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/14-observability/lab/grafana/crm-copilot.json) and refreshes every
10 s:
