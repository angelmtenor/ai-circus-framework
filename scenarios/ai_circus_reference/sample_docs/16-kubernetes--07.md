# 16 — Infrastructure with Kubernetes - Lab

Source: AI Open Training, module 16-kubernetes (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/README.md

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
