# 16 — Infrastructure with Kubernetes - Lab

Source: AI Open Training, module 16-kubernetes (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/README.md

You need Docker, [k3d](https://k3d.io/#installation) and `kubectl`, and module 12's images.

```bash
cd ~/ai-open-training/modules/16-kubernetes/lab
make setup     # the test venv; builds module 12's images if they are missing
```

### Step 0 — A cluster and the lite profile, from nothing

```bash
make k8s-up
```

```text
✓ cluster crm-copilot (kubectl context k3d-crm-copilot)
INFO Successfully imported 6 image(s) into 1 cluster(s)
secret/crm-secrets created
secret/llm-key created
…
deployment.apps/crm-api created
…
job.batch/seed condition met
deployment "crm-api" successfully rolled out
…
✓ http://localhost:8090 · http://api.localhost:8090/docs
```

About two and a half minutes. `make k8s-up` runs five targets, which you can also run one by one:

| Target | Does |
|---|---|
| `make cluster` | `k3d cluster create crm-copilot` with port 8090 to the ingress and at most 6 GB |
| `make images` | `k3d image import`: copies module 12's images into the cluster (no registry) |
| `make secrets` | creates the two Secrets, once |
| `make apply` | `kubectl kustomize k8s/overlays/lite \| kubectl apply -f -` |
| `make wait` | waits for the seed Job and for every Deployment |

k3d also switched your `kubectl` context to `k3d-crm-copilot`. Every `kubectl` below talks to it.

```bash
make pods
```

```text
NAME                           READY   STATUS      RESTARTS   AGE
crm-api-785cf54954-jpsxt       1/1     Running     0          57s
crm-api-785cf54954-tnjbp       1/1     Running     0          57s
crm-mcp-5cf86b49c5-j47dw       1/1     Running     0          57s
llm-gateway-7f7d568c95-57pd2   1/1     Running     0          57s
postgres-0                     1/1     Running     0          57s
prediction-f4668ddbb-99qnb     1/1     Running     0          57s
seed-p7982                     0/1     Completed   3          57s
web-58d555f7c9-5gkqg           1/1     Running     0          57s
web-58d555f7c9-vj4mf           1/1     Running     0          57s
```

Read it. The two crm-api pods have random suffixes: they are interchangeable. `postgres-0` has a
fixed name: a StatefulSet's pod keeps its name and its volume. `seed` restarted 3 times: postgres
was not ready yet, and the Job retried until it was. Nobody had to order them.

Open <http://localhost:8090/customers/C0754>. It is the same page as module 12, without the
knowledge-base box: `lite` has no rag service, and web falls back (module 11).

### Step 1 — Read the manifests

Open [`k8s/base/crm-api.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/lab/k8s/base/crm-api.yaml) next to module 12's
[`compose.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/lab/compose.yaml). Same image, same command, same
settings, same memory limit. New: two replicas, the rolling-update strategy, the two probes, the
requests and the security settings.

Then [`k8s/base/prediction.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/lab/k8s/base/prediction.yaml): the `train` init container runs
`prediction-service train --if-missing`, module 12's train job, before the service starts.

Two settings in every pod are there because we hit the problem while building this lab:
