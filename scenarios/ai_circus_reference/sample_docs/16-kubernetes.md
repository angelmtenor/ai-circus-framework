<!-- AI Open Training, module 16-kubernetes (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/16-kubernetes/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/16-kubernetes.html -->

# 16 — Infrastructure with Kubernetes

> **Goal:** run the same CRM Copilot images on Kubernetes: a local k3d cluster first, then k3s on a VM, in a lite profile with optional observability.
>
> **Level 3 (Production) · Rung 4 (Kubernetes) · ~5 h · Skills Map 2.5, 2.3**

## Why this matters

Kubernetes is the standard way to run many services reliably: self-healing, scaling, rolling updates and declarative configuration. Learning it on your own small cluster, with services you already understand, removes most of the mystery.

Compose runs containers on **one machine** and starts them in order. When a container dies, Compose
restarts it. When the machine dies, everything is gone. Kubernetes runs containers on **a cluster**
of machines. You describe what should be running, and it keeps it that way: it replaces pods that
die, spreads them over machines, adds replicas, and swaps versions without downtime.

The images are module 12's, unchanged. Only the description changes: `compose.yaml` becomes a set
of Kubernetes manifests.

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/16-kubernetes.svg" alt="localhost:8090 through the k3d load balancer and Traefik into the crm-copilot namespace: Deployments, a StatefulSet, a Job, a CronJob, Secrets; beside it, Kustomize's base, components and overlays" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
 http://localhost:8090 ─▶ [ k3d load balancer ] ─▶ Traefik (Ingress) ─┬─ localhost         ─▶ Service web ─▶ 2 pods
                                                                      ├─ api.localhost     ─▶ Service crm-api ─▶ 2 pods
 cluster "crm-copilot" (k3s in one Docker container)                  └─ grafana.localhost ─▶ Service lgtm (obs)
   namespace crm-copilot
     Deployments:  web ×2 · crm-api ×2 · prediction · llm-gateway · crm-mcp · (rag · course-mcp · lgtm)
     StatefulSets: postgres · (qdrant)            Job: seed      CronJob: retrain (03:00)
     Volumes:      postgres data · models · (qdrant data · hf-cache)
     Secrets:      crm-secrets (database password) · llm-key (the API key, as a file)
```

</details>

## Concepts

### From Compose to Kubernetes

| Compose | Kubernetes | Here |
|---|---|---|
| a service | a **Deployment** (stateless) or a **StatefulSet** (has state), which run **pods** | `crm-api` is a Deployment, `postgres` a StatefulSet |
| `container_name`, the service's DNS name | a **Service**: one stable name and address in front of the pods | `http://crm-api:8100`, as in Compose |
| the `proxy` (Caddy) with a published port | an **Ingress**, served by an ingress controller (Traefik in k3s) | [`ingress.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/16-kubernetes/lab/k8s/base/ingress.yaml) |
| a named volume | a **PersistentVolumeClaim** | `models`, postgres' `data` |
| `environment:` | `env:` in the pod, a **ConfigMap** for settings, a **Secret** for secrets | `llm-settings`, `crm-secrets`, `llm-key` |
| `healthcheck:` | **probes**: liveness and readiness | `/healthz`, `/readyz` |
| `mem_limit:` | **requests** (reserved) and **limits** (the most it may use) | the same limits as module 12 |
| a job (`restart: "no"`) | a **Job**, or an **init container** | `seed` is a Job, `train` an init container |
| `depends_on:` | nothing: readiness probes and init containers instead | see below |
| profiles (`--profile ai`) | **Kustomize** overlays and components | `lite`, `full`, `obs` |

A **pod** is one or more containers that share a network address and volumes, scheduled together on
one machine (a **node**). You rarely create pods yourself: a Deployment does, and replaces any that
disappear. A **namespace** groups everything of one application: `kubectl delete namespace
crm-copilot` would remove all of it, and nothing else in the cluster.

### Desired state

You never tell Kubernetes "start this container". You apply a document that says "two pods of
crm-api, this image, these settings". Controllers compare that **desired state** with what is
running, all the time, and fix any difference. A pod deleted, a node lost, a new image: the
same loop handles all of them. That is why a deleted pod comes back without you doing anything.

### No `depends_on`

Compose starts `crm-api` after `seed` has finished. Kubernetes starts everything at once and
lets each part wait in its own way:

| Need | Tool | Here |
|---|---|---|
| don't send traffic until it can answer | **readiness probe** | crm-api's `/readyz` answers 503 until the seed Job has loaded customers |
| do something before the service starts | **init container** | prediction trains a model if there is none; rag indexes the documents if they are not indexed |
| run once, retry on failure | **Job** | `seed` retries while postgres is still starting (`backoffLimit`) |
| restart if stuck | **liveness probe** | `/healthz` on every service |

### Probes, requests and limits

**Readiness** decides whether a pod gets traffic. **Liveness** decides whether it is restarted.
Never point liveness at something outside the pod, such as a database: if the database goes down,
Kubernetes would restart every healthy pod in a loop.

A **request** is what the scheduler reserves for a pod on a node. A **limit** is the most it may
use. A pod that goes over its memory limit is killed (`OOMKilled`) and restarted. The limits here
are module 12's `mem_limit`, and a test checks that they still match.

### Kustomize: one base, several profiles

[Kustomize](https://kustomize.io/) (built into `kubectl`) builds the final manifests from plain
YAML files, without templates:

```text
k8s/base/                   the core: namespace, postgres, seed, crm-api, prediction, retrain, web, ingress
k8s/components/assistant/   llm-gateway + crm-mcp (+ the llm-settings ConfigMap)
k8s/components/rag/         qdrant + rag + course-mcp
k8s/components/obs/         module 14's Grafana stack + OpenTelemetry patches for every service
k8s/overlays/lite/          base + assistant                ~1.9 GB for the whole node
k8s/overlays/full/          base + assistant + rag
k8s/overlays/obs/           base + assistant + rag + obs    ~3.5 GB
```

A **component** adds resources and **patches**. The `obs` component patches every Python
deployment: it wraps the command in `opentelemetry-instrument` and adds the OTel settings, exactly
what module 14's `compose.otel.yaml` did. The service name comes from the pod's own `app` label
(the **downward API**), so one patch fits all seven services.

### Secrets on Kubernetes

A Kubernetes **Secret** holds a few key-value pairs, and a pod gets them as environment variables
or as files. Here, `crm-secrets` (the database password, random) is made by `make secrets`, not
written in any file of the repo. `llm-key` is mounted into the gateway as
`/run/secrets/anthropic_api_key`, the file module 15's gateway already reads, with mode `0440`
for its group only. Two more things to know: a Secret is only base64, not encrypted (anyone who may
read Secrets in the namespace can read it), and in production it usually comes from a secret store
(Vault, a cloud key vault) through an operator.

### Pod security

The namespace enforces the **restricted** [Pod Security Standard](https://kubernetes.io/docs/concepts/security/pod-security-standards/):
Kubernetes refuses any pod that runs as root, can gain privileges, keeps Linux capabilities or has
no seccomp profile. Every pod here also has a **read-only root filesystem** (it can write only to
its volumes and `/tmp`) and **no token for the Kubernetes API**, except the retrain job, which
needs one. Together they shrink what an attacker can do with a compromised container.

The Grafana stack of the `obs` profile runs as root, so that profile relaxes the namespace to
**baseline** and keeps `warn: restricted`. `kubectl apply` then prints the warning, and you can see
the trade-off you made.

### k3d, k3s, and a real cluster

[k3s](https://k3s.io/) is a small, complete Kubernetes distribution (one binary, about 500 MB of
RAM). [k3d](https://k3d.io/) runs k3s inside Docker containers, so a cluster on your laptop takes
20 seconds to create and one command to delete. On a VM, you install k3s itself. On a cloud
(AKS, EKS, GKE) the provider runs the control plane. The manifests stay the same; only the
ingress, the storage class and how images reach the nodes change.

## Lab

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

Open [`k8s/base/crm-api.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/16-kubernetes/lab/k8s/base/crm-api.yaml) next to module 12's
[`compose.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/12-docker-compose-app/lab/compose.yaml). Same image, same command, same
settings, same memory limit. New: two replicas, the rolling-update strategy, the two probes, the
requests and the security settings.

Then [`k8s/base/prediction.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/16-kubernetes/lab/k8s/base/prediction.yaml): the `train` init container runs
`prediction-service train --if-missing`, module 12's train job, before the service starts.

Two settings in every pod are there because we hit the problem while building this lab:

- `enableServiceLinks: false`. By default Kubernetes adds variables such as
  `WEB_PORT=tcp://10.43.193.69:8104` to every pod, one set per Service. Our web app reads its port
  from `WEB_PORT`, and crashed with `Input should be a valid integer … 'tcp://10.43…'`. We use DNS
  names, so we turn the old variables off.
- `automountServiceAccountToken: false`. Every pod gets a token for the Kubernetes API by default,
  mounted under `/var/run/secrets/`. Our gateway mounts its key at `/run/secrets` (the same place:
  `/var/run` is `/run`), and the pod failed to start. Turning the token off fixed it, and is safer:
  these pods never call the Kubernetes API.

To see the final YAML of a profile without applying it:

```bash
kubectl kustomize --load-restrictor LoadRestrictionsNone k8s/overlays/lite | less
```

### Step 2 — Delete a pod

```bash
make chaos
```

It sends 100 page views (web → crm-api → prediction, one every 0.1 s) and, two seconds in, deletes
one of the two crm-api pods:

```text
pod "crm-api-644885f567-9dbt4" deleted
    100 200
NAME                       READY   STATUS    RESTARTS   AGE
crm-api-644885f567-5bb49   1/1     Running   0          19s
crm-api-644885f567-dv5tg   1/1     Running   0          2m4s
```

Every request succeeded. The Service stopped sending traffic to the deleted pod, the other replica
answered, and the Deployment started a replacement (19 seconds old). Now delete both at once:

```bash
make chaos ALL=1
```

```text
     95 200
      4 502
      1 504
```

With no replica left, a few requests failed until the new pods were ready. Two replicas protect
you from one failure, not from all of them. In production a **PodDisruptionBudget** stops
voluntary disruptions (node upgrades, `kubectl drain`) from taking all of them at once.

### Step 3 — Scale, roll out, roll back

```bash
make scale D=web N=3
```

```text
deployment.apps/web scaled
deployment "web" successfully rolled out
```

A new version, rolled out pod by pod while you keep browsing (in a second terminal, `make load`):

```bash
make rollout
```

```text
deployment.apps/web env updated
deployment "web" successfully rolled out
REVISION  CHANGE-CAUSE
1         <none>
2         <none>
3         rag timeout 60 s -> 30 s
```

```bash
make rollback
make load
```

```text
deployment "web" successfully rolled out
    100 200
```

`maxUnavailable: 0, maxSurge: 1`: Kubernetes starts one new pod, waits until it is **ready**, then
stops one old pod, and repeats. Our first try lost 1 request in 100. When a pod is deleted, it is
removed from the Service and gets its stop signal **at the same time**, and the ingress still sent
it a request. The fix is in every web-facing pod: `preStop: sleep 5`, so the pod keeps serving
for five seconds while the rest of the cluster catches up. After that: 100 out of 100.

### Step 4 — The nightly retraining

[`k8s/base/retrain.yaml`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/16-kubernetes/lab/k8s/base/retrain.yaml) is a **CronJob**: every night at 03:00 it
trains a new model on the `models` volume, then runs `kubectl rollout restart deployment/prediction`.
The prediction pods roll over, and each new pod loads the new model. Run it now:

```bash
make retrain-now
```

```text
job.batch/retrain-142859 created
job.batch/retrain-142859 condition met
{"ts": "…", "service": "prediction", "msg": "drift reference → /data/models/reference.json"}
deployment.apps/prediction restarted
deployment "prediction" successfully rolled out
```

To restart a deployment, the job needs the Kubernetes API, so it gets an identity (a
**ServiceAccount**) and permissions (a **Role**) for exactly that:

```bash
kubectl -n crm-copilot auth can-i patch deployment/prediction --as=system:serviceaccount:crm-copilot:retrain
kubectl -n crm-copilot auth can-i patch deployment/web --as=system:serviceaccount:crm-copilot:retrain
kubectl -n crm-copilot auth can-i get secrets --as=system:serviceaccount:crm-copilot:retrain
```

```text
yes
no
no
```

This is least privilege (module 15), applied to machines. Module 13 does retraining properly, with
a registry and a promotion step. Here the point is the CronJob and its permissions.

### Step 5 — The full profile, with observability

```bash
make apply PROFILE=obs
make wait
```

```text
Warning: would violate PodSecurity "restricted:latest": … container "lgtm" must set securityContext.runAsNonRoot=true …
deployment.apps/lgtm created
…
deployment "rag" successfully rolled out
```

That is the warning described above. The first start of `rag` takes a minute or two: its init
container downloads the embedding model into the `hf-cache` volume and indexes both scenarios.
(Our first try failed here with `Read-only file system`: the Hugging Face library writes to
`~/.cache` by default. `HF_HOME` now points it at the volume. A read-only root filesystem shows
you every place a program writes to.)

The knowledge-base box is back on <http://localhost:8090/customers/C0754>. Make some traffic
(`make load`), then open <http://grafana.localhost:8090/d/crm-copilot>: module 14's dashboard,
unchanged, now fed from inside the cluster. In **Explore → Tempo**, one page view:

```text
web          web-5d78d5cb8b-c6llg          GET /customers/{customer_id}        50.3 ms
web          web-5d78d5cb8b-c6llg          GET                                 32.4 ms
crm-api      crm-api-54dff56f9c-lqgxd      GET /customers/{customer_id}/insight 30.8 ms
crm-api      crm-api-54dff56f9c-lqgxd      POST                                12.6 ms
prediction   prediction-5bf5c498cc-f86mn   POST /predict                       11.3 ms
crm-api      crm-api-54dff56f9c-lqgxd      POST                                 2.8 ms
llm-gateway  llm-gateway-999b74c68-j5ncq   POST /v1/messages                    1.8 ms
23 spans
```

Each span now carries `k8s.pod.name` (also from the downward API), so you can see which of the two
replicas served each request.

```bash
make top
```

```text
NAME                          CPU(cores)   MEMORY(bytes)
crm-api-54dff56f9c-dtkz5      29m          79Mi
lgtm-5bf4966cd-wnvbj          86m          1067Mi
prediction-5bf5c498cc-f86mn   41m          205Mi
rag-79476b694c-bj9wr          5m           384Mi
…
```

### Step 6 (optional) — The same on a k3s VM

On a Linux VM with 4 GB or more (any cloud, or a local VM):

```bash
curl -sfL https://get.k3s.io | sh -
sudo k3s kubectl get nodes
```

Then, from your laptop: copy `/etc/rancher/k3s/k3s.yaml` from the VM to your machine, replace
`127.0.0.1` with the VM's address, and use it as your kubeconfig. Images must reach the VM: push
them to a registry (module 15's pipeline publishes them to GHCR) and change the `image:` lines with
an overlay ([`images:`](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/images/)
in a `kustomization.yaml`). Then `make secrets apply wait` with your context. Ingress host names
become real DNS names, and HTTPS comes from cert-manager.

### Step 7 — Tests, and clean up

```bash
make check
```

```text
16 passed
✓ check complete
```

The tests need `kubectl` but no cluster. They build all three profiles and check: the restricted
security settings, probes, requests and limits, images pinned by digest, the retrain job's
permissions, the secret mount, the OTel patches against module 14's `compose.otel.yaml`, and that
each deployment has the same command, settings and memory limit as its service in module 12's
`compose.yaml`. If one of them changes, a test says where.

```bash
make k8s-down   # delete the cluster and everything in it
```

To pause it instead: `k3d cluster stop crm-copilot`, and later `k3d cluster start crm-copilot`.

## Challenges

1. **A HorizontalPodAutoscaler on crm-api.** k3s ships metrics-server. Add an HPA (target 50 % CPU,
   2 to 5 replicas), then load it (`hey` or a loop of `make load`) and watch
   `kubectl get hpa -w` add pods.
2. **Network policies.** Allow only `crm-api` and `crm-mcp` to reach `postgres`… then only
   `crm-api`. And only `llm-gateway` may leave the cluster (to the LLM provider). Check that
   `kubectl exec deploy/web -- python -c "import urllib.request; urllib.request.urlopen('https://example.com')"` fails.
3. **Module 15 on Kubernetes.** Add Keycloak and oauth2-proxy as a component, with the realm
   file in a ConfigMap and the client secrets in a Secret, and turn on the token checks.
4. **A local model on a GPU node.** Add an Ollama Deployment with `nvidia.com/gpu: 1` and point the
   gateway at it (`LLM_GATEWAY_PROVIDER=ollama` in the `llm-settings` ConfigMap).

## Done when…

- [ ] `make k8s-up` brings up the lite profile from scratch
- [ ] A deleted pod comes back without you doing anything
- [ ] The observability bundle shows traces from inside the cluster

## Going further

- [Kubernetes basics](https://kubernetes.io/docs/tutorials/kubernetes-basics/)
- [k3d](https://k3d.io/) · [k3s](https://docs.k3s.io/)
- [Kustomize](https://kustomize.io/) · [components](https://kubectl.docs.kubernetes.io/guides/config_management/components/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes failure stories](https://k8s.af/): how real clusters break, and what people learned
- Infrastructure as code, to create the VM or the cloud cluster itself: [OpenTofu](https://opentofu.org/) or [Terraform](https://developer.hashicorp.com/terraform);
  more tools in the [ai-circus landscape](https://github.com/angelmtenor/ai-circus/blob/main/reference/landscape.md#engineering-and-infrastructure)
