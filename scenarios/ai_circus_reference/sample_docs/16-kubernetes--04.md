# 16 — Infrastructure with Kubernetes - Concepts

Source: AI Open Training, module 16-kubernetes (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/README.md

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
