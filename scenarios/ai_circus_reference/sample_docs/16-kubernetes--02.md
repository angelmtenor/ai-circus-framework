# 16 — Infrastructure with Kubernetes - Why this matters

Source: AI Open Training, module 16-kubernetes (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/README.md

Kubernetes is the standard way to run many services reliably: self-healing, scaling, rolling updates and declarative configuration. Learning it on your own small cluster, with services you already understand, removes most of the mystery.

Compose runs containers on **one machine** and starts them in order. When a container dies, Compose
restarts it. When the machine dies, everything is gone. Kubernetes runs containers on **a cluster**
of machines. You describe what should be running, and it keeps it that way: it replaces pods that
die, spreads them over machines, adds replicas, and swaps versions without downtime.

The images are module 12's, unchanged. Only the description changes: `compose.yaml` becomes a set
of Kubernetes manifests.

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/16-kubernetes.svg" alt="localhost:8090 through the k3d load balancer and Traefik into the crm-copilot namespace: Deployments, a StatefulSet, a Job, a CronJob, Secrets; beside it, Kustomize's base, components and overlays" width="100%"></p>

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
