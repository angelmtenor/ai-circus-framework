# 16 — Infrastructure with Kubernetes - Concepts

Source: AI Open Training, module 16-kubernetes (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/README.md

### From Compose to Kubernetes

| Compose | Kubernetes | Here |
|---|---|---|
| a service | a **Deployment** (stateless) or a **StatefulSet** (has state), which run **pods** | `crm-api` is a Deployment, `postgres` a StatefulSet |
| `container_name`, the service's DNS name | a **Service**: one stable name and address in front of the pods | `http://crm-api:8100`, as in Compose |
| the `proxy` (Caddy) with a published port | an **Ingress**, served by an ingress controller (Traefik in k3s) | [`ingress.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/lab/k8s/base/ingress.yaml) |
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
