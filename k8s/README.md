# Kubernetes (k3s) — local single-node dev

Dev-parity manifests for running this platform on a local [k3d](https://k3d.io/) cluster
(k3s-in-Docker) instead of `docker compose` — **not** a production/multi-node setup. Images are
built locally and imported straight into the cluster's containerd (no registry, no
`imagePullSecrets`), and k3d's bundled Traefik serves the exact same `*.localhost` hostnames the
compose setup uses, so `make verify`'s checks are reusable unchanged.

## Why k3d

The rest of this repo's tooling is Docker-based (`docker build`, `docker compose`) — k3d runs k3s
*inside* Docker, so `k3d image import` reuses the same local image cache `make k3s-build` already
populated, with none of bare k3s's systemd install footprint or `k3s ctr images import`
tarball round-trip.

## Prerequisites

- Docker (already required for the rest of this repo)
- [`k3d`](https://k3d.io/#installation)
- [`kubectl`](https://kubernetes.io/docs/tasks/tools/#kubectl)
- `.env` and `infra/traefik/console.htpasswd`/`infra/seaweedfs/s3.json` already bootstrapped —
  run `make bootstrap` first if you haven't (see root README's "Getting started")

## Layout

```
k8s/
  base/            # namespace, shared config, infra (postgres/keycloak/qdrant/seaweedfs),
                    # every backend Deployment + Service + IngressRoute, kustomization.yaml
  jobs/             # etl-tabular / training / etl-vectorize — one-shot batch.Job manifests,
                    # applied manually via `make k3s-pipeline`, not part of `make k3s-up`;
                    # plus dl-training-job.yaml (per-scenario template) and gpu-smoke-pod.yaml
  deep-learning/    # optional overlay: dl-inference (make k3s-dl-up), never part of k3s-up
  llm-serving/      # optional overlay: vLLM on the GPU, behind llm-gateway (make k3s-vllm-up), never part of k3s-up
  chat-ui/          # optional overlay: Open WebUI at chat.localhost, Keycloak sign-in, MCP doors through the
                    # gateway with each user's token (make k3s-chat-ui-up, docs/adr/0021), never part of k3s-up
  chat-ui-librechat/ # optional overlay: LibreChat + its MongoDB at librechat.localhost, same sign-in and MCP path
                    # (make k3s-librechat-up, docs/adr/0026), never part of k3s-up; one chat UI at a time
  mcp-lite/         # the MCP lite profile: base's Postgres/Keycloak/Valkey/llm-gateway + mcp-examples + one chat UI
                    # (open-webui/ or librechat/), on its own cluster (make k3s-mcp-lite, docs/adr/0027)
  mcp-examples/     # optional overlay: crm-mcp (built with libs/mcp-kit) in front of crm-api, per-API tokens
                    # (make k3s-mcp-examples-up, docs/adr/0022), never part of k3s-up
  data-platform/    # optional data tiers — core (Kafka, data-ingest, data-api, data-transform), analytics,
                    # bi, governance — one overlay each (make k3s-data-core-up … k3s-data-showcase)
infra/k3s-gpu/      # k3s node image with the NVIDIA runtime + device plugin (GPU clusters)
```

Plain YAML + a single Kustomize base — no overlays, no Helm chart. This is deliberately as flat
as a working setup allows: dev-parity for one local cluster doesn't need per-environment overlays.

## Workflow

```bash
make k3s-cluster    # create the local k3d cluster (idempotent) — port 80, ./scenarios bind-mounted
make k3s-build      # docker build every service image, tagged ai-circus/<service>:local
make k3s-import     # import those images into the k3d cluster's containerd
make k3s-secrets    # generate the per-workload/traefik-basicauth/seaweedfs-s3-config Secrets
make k3s-up         # kubectl apply -k k8s/base
make k3s-wait       # wait for every pod to actually be Ready (not just Running)
make k3s-pipeline   # run the ETL -> training pipeline (every tabular_ml scenario, not just
                    # churn — SCENARIOS is unset/empty) as k8s Jobs
make k3s-verify     # reuse `make verify`'s curl checks against this cluster
```

Or run the first six of those in one shot with `make k3s-all` (still run `make k3s-pipeline`/
`make k3s-verify` yourself afterward — they're not part of it, since they're separate steps, not
"getting the cluster up").

**`make k3s-pipeline` is required, not optional, before any `tabular_ml` scenario can serve a
prediction** — a freshly created or freshly recreated cluster (including after `k3d cluster
delete`/`k3s-cluster` again, e.g. to recover from Gotcha 8) starts with zero trained model
artifacts in SeaweedFS. Skipping it doesn't fail loudly at deploy time: `k3s-up`/`k3s-wait`/
`k3s-verify` all pass, because they only check that `prediction` is reachable, not that any
scenario actually has a model — the first real prediction request 503s instead, with `No trained
model artifacts for scenario='<slug>' (org='<org>', fallback org='demo' also has none — has
`training` run for it?)`. `make k3s-vectorize` runs `k8s/jobs/etl-vectorize-job.yaml` (the
`conversational_rag` counterpart — plus every `assisted_form`/`tabular_ml` scenario with `documents` — seeding
each scenario's document catalog into Qdrant and the tenant's bucket). A fresh cluster needs it too, or
RAG answers find nothing and the case desk's reading room lists no documents. It takes ~20 min on CPU
(`local-embed`), so run it detached. To re-index only what changed, name the scenarios:
`make k3s-vectorize SCENARIOS=framework_architecture` (a comma-separated list; it sets `SCENARIOS` on the
Job, which the service's settings no longer override with a profile default).

### Deep learning (optional) and GPUs

The `kind: deep_learning` scenarios — `symptom_triage` (NLP) and `chest_xray_pneumonia` (computer
vision) in healthcare; `solar_cell_inspection` (computer vision), `pcb_visual_inspection` and the harder
`screw_visual_inspection` (computer-vision anomaly detection) in manufacturing; and `wildfire_smoke_watch` (a six-camera lookout wall) in public safety — are served by a separate, opt-in `dl-inference` pod (onnxruntime only, no torch) and trained by
`dl-training`. **Training is never part of `make all`/`k3s-all`** — minutes on a GPU, far longer
on a CPU:

```bash
make k3s-all-dl        # k3s-all + build/import the DL images + deploy dl-inference (no training)
make dl-gpu-check      # does this host have a GPU? does the cluster expose one?
make dl-train-nlp      # fine-tune on THIS host's GPU (CPU asks first), publish to SeaweedFS
make dl-train-cv       #   "  (chest X-ray + solar cells) — dl-inference serves the new model within a minute, no restart
make dl-train-anomaly  # PCB + screw anomaly detectors: frozen DINOv2 + memory bank of good-part patches
make k3s-dl-train-nlp  # the same as an in-cluster Job (CPU budget unless the cluster has a GPU)
```

Admins get the same in-cluster training button, GPU status and each model's card (trained on
which device, held-out metrics) under **Platform → Deep Learning** in the UI.

**Giving the cluster the GPU.** k3d attaches GPUs only when a cluster is *created*, and only if
Docker can pass one through:

1. Once, as root: `sudo ./scripts/setup_gpu_containers.sh` — installs the NVIDIA Container
   Toolkit into Docker (native Linux with a working driver, or WSL2 with the Windows driver).
2. `make k3s-cluster` (`K3S_GPU=auto`, the default) now detects Docker's `nvidia` runtime and
   creates the node from `ai-circus/k3s-gpu` (infra/k3s-gpu/: k3s on Ubuntu + NVIDIA Container
   Toolkit + the NVIDIA device plugin v0.20.1, which supports WSL2) with `--gpus all`. An existing
   CPU-only cluster must be recreated: `k3d cluster delete ai-circus && make k3s-all-dl`.
3. `make k3s-gpu-smoke` runs `nvidia-smi` in a pod (`runtimeClassName: nvidia`, one
   `nvidia.com/gpu`) to prove it end to end.

Verified on WSL2 (RTX 4070 Laptop, driver 610.62, k3s v1.35.5): the device plugin logs
`Detected platform: wsl` and the node advertises `nvidia.com/gpu: 1`. Two things this needed:
GPU clusters are created with `--disable-cloud-controller` — on the Ubuntu-based GPU node the
embedded cloud-controller-manager otherwise loses a startup race for its RoleBinding and
restart-loops the whole server (k3s-io/k3s#7328; a single-node k3d cluster doesn't need it) —
and `setup_gpu_containers.sh` looks for `nvidia-smi` in `/usr/lib/wsl/lib` itself, since
`sudo`'s `secure_path` drops it from `PATH` on WSL.

On a GPU cluster `make k3s-up` also runs `make k3s-gpu-telemetry`: it patches
`data-platform-manager` onto the `nvidia` RuntimeClass with `NVIDIA_DRIVER_CAPABILITIES=utility`
(`k8s/gpu/`), so the admin **Platform → Health** tab can read GPU utilization, memory,
temperature and power through NVML. It never requests `nvidia.com/gpu` (training Jobs keep the
GPU) and gets no CUDA libraries; on a CPU-only cluster the target does nothing.

With a GPU in the cluster, `make k3s-dl-build` builds the CUDA flavour of the dl-training image
(`DL_TRAINING_TORCH=auto`), and data-platform-manager requests `nvidia.com/gpu` + the `nvidia`
RuntimeClass for every training Job it starts; without one, Jobs use each scenario's CPU budget.


**Train on another machine, serve here.** dl-inference only needs a CPU. On the GPU machine, with
this repo's revision and its stack running: `make dl-train SCENARIOS=…`, then
`make dl-artifacts-export SCENARIOS=… FILE=dl-models.tar`. Copy the file over, then here:
`make dl-artifacts-import FILE=dl-models.tar` and `kubectl -n ai-circus rollout restart deployment/dl-inference`.
Metrics in a manifest are the training machine's: int8 weights used to depend on the CPU
(`reduce_range`, `services/dl-training/src/dl_training/core/export.py`).

### Pausing vs. tearing down

Not working the demo but staying in WSL? `k3d cluster stop/start` stops the cluster's containers
(freeing CPU/RAM) without deleting any pod, volume, or Secret state — much cheaper than deleting
and redoing `k3s-all` later:

```bash
make k3s-pause         # stop the cluster's containers — state is kept
make k3s-resume        # start it back up — run `make k3s-wait` after to confirm pods are Ready
make k3s-resume-lite   # same, but without the heavy rarely-used pods (see below) + k3s-wait
make k3s-all-lite      # fresh cluster in lite mode: k3s-all with the skipped pods scaled to 0 right after k3s-up
```

**Lite mode — running on less RAM.** The full `k8s/base` set idles at ~7 GB of pod RSS, which is
what forces the 12 GB VM. `make k3s-lite` scales the Deployments in `K3S_LITE_SKIP` to 0 replicas
on the running cluster; `make k3s-resume-lite` is `k3s-resume` + `k3s-lite` + `k3s-wait` in one
go, and `make k3s-full` scales them back to 1. The default skip list is the heaviest pods the
day-to-day demo never touches — `mlflow` (~350 Mi, MLOps monitor) and `agui-voice` (~830 Mi,
only voice mode uses it) — roughly 1.2 GB less. Langfuse and its ClickHouse/Valkey dependencies
deliberately stay on so GenAI tracing keeps working, and so does `data-platform-manager` (it
backs the admin **Platform** health dashboard, the natural place to check on a lite cluster);
drop them too if you need to go lower:

```bash
make k3s-lite K3S_LITE_SKIP="mlflow agui-voice data-platform-manager langfuse-web langfuse-worker"
```

While lite, voice mode and `mlflow.localhost` are unavailable and the Platform health dashboard
shows those two as stopped (every other view is unaffected — `make k3s-verify` still passes). The
same dashboard can do this per service without `make`: **Platform → Health** has Start/Stop on
the optional services (`agui-voice`, `mlflow`, Langfuse web + worker + ClickHouse, `dl-inference`,
`kafka`), and the same tab shows which pods are actually using the memory. The scale
is cluster state, so it survives a plain `k3s-pause`/`k3s-resume`; `make k3s-up` (a fresh
`kubectl apply -k`) or `make k3s-full` restores every replica. `make k3s-wait` works unchanged in
either mode — `kubectl rollout status` reports a 0-replica Deployment as rolled out immediately.

**Platform demo — `make k3s-demo-platform`.** For a demo that shows the platform itself (unlike
`k3s-demo`, which turns the admin Platform dashboard and Langfuse off): it resumes the cluster (or
keeps a running one), turns voice mode and the Platform dashboard on and MLflow off, scales to 0
any add-on an earlier session left running (Data Platform core: Kafka, data-ingest, data-api; the
MCP example: crm-api, crm-mcp), and leaves Langfuse (web + worker + ClickHouse) off unless
`LANGFUSE=1`. During the demo, **Platform → Health → Start** on Langfuse brings it up live in
about a minute. Every scenario kind works except deep learning (`dl-inference` is not in
`k8s/base`) and data products (they need `k3s-data-core-up`). Measured on 2026-12-06: ~4.7 GiB of
pod RSS (llm-gateway ~1 GiB, Keycloak ~0.6, voice ~0.5, prediction ~0.4, the rest smaller), plus
~0.2 GiB of kube-system and the k3s server itself; Langfuse adds ~1.6 GiB. It ends with `make
k3s-drop-cache`, which hands the Linux page cache back to Windows (with passwordless sudo; otherwise
it prints the command to run). Verify with `make k3s-verify VERIFY_SKIP="langfuse mlflow"`.

Resuming brings pods back with the *exact* images they already had — if you also rebuild
(`make k3s-build k3s-import`) after resuming, those pods keep running their old container content
regardless, since `kubectl apply` only restarts a pod when the Deployment spec text itself
changes (the image tag string `ai-circus/<service>:local` never does). Explicitly
`kubectl -n ai-circus rollout restart deployment/<service>` for every service you rebuilt, or
nothing you test afterward reflects the new build (see the `k3s-deploy-verify` skill's Gotcha 5).

This is different from `make k3s-down` (deletes the applied k8s manifests, cluster keeps running)
and `k3d cluster delete ai-circus` (deletes the cluster itself, full wipe including volumes) —
see "Tear down" below.

**After a Docker daemon or host restart** (a WSL `--shutdown`, a reboot) the cluster's containers
come back on their own, but Docker may hand the server node and the load balancer each other's
IP — k3s then crash-loops (`failed to find interface with specified node ip`) and `kubectl` only
answers for seconds at a time. The `k3s-deploy-verify` skill's Gotcha 8 has the two-line
recovery (restart the two containers in the order that restores the server's old IP). To make
it impossible, create the cluster with a pinned subnet: `make k3s-cluster K3S_SUBNET=172.28.0.0/16`
— k3d then assigns static node IPs (its `--subnet` is marked experimental, so this is opt-in).

Open `http://aiopen.localhost` once `k3s-verify` passes — same login flow as the docker-compose
setup. `ui-react`'s bundled default for `VITE_PLATFORM_REGISTRY_URL` is `http://localhost:8010`
(matching docker-compose.yml's `127.0.0.1:8010` host-published port), so the browser needs a
standing port-forward to `platform-registry`'s loopback-only API — unlike `k3s-verify`'s own
port-forward, which only lives for that one command. `make k3s-wait` (and therefore `make
k3s-all`/`make k3s-resume` + `k3s-wait`) starts this automatically via `make k3s-portforward`
(`scripts/k3s_portforward.sh`). Wherever systemd runs a per-user manager — native Linux, and WSL
with `systemd=true` in `/etc/wsl.conf` — it installs it as the systemd user service
`ai-circus-portforward-<cluster>`: enabled at boot (lingering on, so no login is needed) and
restarted 5 s after `kubectl` exits, which it does whenever the platform-registry pod restarts or
while the cluster is still coming up after a reboot. So the forward survives reboots and pod
restarts with nothing to re-run. `make k3s-pause`/`make k3s-down` stop it (it stays enabled for the
next boot); `make k3s-portforward-uninstall` removes the service. Without user systemd (or with
`K3S_PORTFORWARD_SERVICE=0`) it is a plain background process with its PID in
`/tmp/k3s-portforward-<cluster>.pid`, which dies with the machine — re-run `make k3s-portforward`
after a reboot there.

Optional MCP forwards, `make k3s-mcp-portforward`, do the same for rag-agent on `localhost:8031`
(`RAG_AGENT_MCP_PORT`) and, when the Data Platform is up, data-api on `localhost:8032`
(`DATA_API_MCP_PORT`), and the assistant's model doors on `localhost:8034` (`ASSISTANT_MCP_PORT`,
docs/adr/0031): MCP clients on this machine (Claude Code, MCP Inspector…) reach a scenario's
`/mcp/{slug}` door there, since `*.localhost` resolves in browsers and curl but not for every client
(docs/adr/0019). The same target forwards the MCP gateway in front of both doors, llm-gateway's
`/mcp/{slug},{slug}`, on `localhost:8033` (`MCP_GATEWAY_PORT`, docs/adr/0020). Their services are
`ai-circus-portforward-<cluster>-rag-agent`, `…-data-api`, `…-assistant` and `…-llm-gateway`;
`make k3s-mcp-portforward-uninstall` removes them. They are never started automatically.

The optional chat UI, `make k3s-chat-ui-up` (docs/adr/0021), serves Open WebUI at `http://chat.localhost`.
It first runs `scripts/chat_ui_identity.py`, which brings the live Keycloak realm up to
`infra/keycloak/realm-export.json` (`--import-realm` only applies that file on a realm's first boot),
creates the `lite-demo` tenant with `admin@lite-demo.local` (the most reach), `analyst@lite-demo.local` and
`manager@lite-demo.local` (the
password is `CHAT_UI_DEMO_PASSWORD` in `.env`, generated with the other `CHAT_UI_*` keys) and grants it
the scenarios the chat reaches. Keycloak's login asks for the username first, then the password
(organizations are on). In a chat, switch a door on from the Integrations menu (Tools). `make
k3s-chat-ui-down` removes the pod and keeps its volume and the demo tenant.

The second chat UI, `make k3s-librechat-up` (docs/adr/0026), serves LibreChat at `http://librechat.localhost`
with its own MongoDB. It runs the same identity step (the `librechat` client, its `LIBRECHAT_*` keys in `.env`)
and signs in the same demo users. Pick a server from the composer's **MCP Servers** menu; the servers come
from `mcp/catalog.yaml` (`k8s/chat-ui-librechat/librechat-config.yaml`). On a 16 GB laptop run one chat UI
at a time. `make k3s-librechat-down` removes both pods and keeps the database volume and the demo tenant.

The MCP lite profile, `make k3s-mcp-lite` (docs/adr/0027), runs the MCP Lite Stack alone on its own k3d cluster
`mcp-lite`: Postgres and Keycloak, llm-gateway (models and the MCP gateway) with Valkey, crm-mcp + crm-api and one chat UI
(`CHAT_UI=open-webui`, the default, or `librechat`), about 3 GB. It uses its own kubeconfig file (`export
KUBECONFIG=$(k3d kubeconfig write mcp-lite)` to use kubectl on it) and holds port 80, so pause the framework cluster
first (`make k3s-pause`; `make k3s-resume` afterwards). `make k3s-mcp-lite-verify` signs the demo users in and checks
every kit server's tools against the catalog through the gateway; `make k3s-mcp-lite-down` deletes the cluster.
`OBS=1` adds the observability bundle (`make k3s-obs-up` against the lite cluster, ~1 GiB, Grafana at
`http://grafana.localhost`), and the verify step then also checks metrics, audit lines and traces of those calls.

`make k3s-mcp-examples-up` (docs/adr/0022) builds and deploys `crm-api` and `crm-mcp`, an MCP server built with
`libs/mcp-kit` in front of an API that only accepts tokens issued for it. It runs the same realm sync (the `crm-mcp`
and `crm-api` clients, Keycloak's token exchange, `CRM_MCP_CLIENT_SECRET` in `.env`). The MCP gateway serves it as
`/mcp/crm` and the chat UI lists it as "Customers (CRM)". `make k3s-mcp-examples-down` removes both.

If login still fails client-side with a generic `Failed to fetch` (the `/llm-settings/
active-model` call gets `ERR_CONNECTION_REFUSED`), check the browser devtools Network tab and
confirm the port-forward is actually running (`ss -tlnp | grep 8010`; its log is
`journalctl --user -u ai-circus-portforward-<cluster>`, or `/tmp/k3s-portforward-<cluster>.log`
without user systemd) — `make k3s-verify` only exercises curl-reachable Traefik routes and won't
catch this class of failure.
Re-run `make k3s-secrets` any time `.env`/`infra/traefik/console.htpasswd`/
`infra/seaweedfs/s3.json` change; re-run `make k3s-build k3s-import` and
`kubectl -n ai-circus rollout restart deployment/<service>` after code changes.

To actually tear down (not just pause — see above): `make k3s-down` deletes the applied manifests
(StatefulSet PVCs are retained by k8s convention), or `k3d cluster delete ai-circus` for a full
wipe including all volumes.

## Verified

The full `k3s-cluster` -> `k3s-verify` -> `k3s-pipeline` sequence above, plus a real browser
session (login, an ML prediction with SHAP, and a RAG chat turn), all pass against this manifest
set on a local k3d cluster:

| Login | ML prediction (SHAP) | RAG chat |
| --- | --- | --- |
| ![Login](../docs/screenshots/k3s-login.png) | ![ML prediction](../docs/screenshots/k3s-ml-predictions.png) | ![RAG chat](../docs/screenshots/k3s-rag-chat.png) |

## Design notes

- **Secrets are never committed.** `make k3s-secrets` (`scripts/k3s_generate_secrets.sh`) creates
  them from local, gitignored files — the same rule `.env` itself follows. `.env` stays the single
  file you edit, but the script fans it out into one small Secret per workload (`postgres-
  credentials`, `prediction-secrets`, `rag-agent-secrets`, ...), each containing only the keys that
  workload's docker-compose.yml `environment:` block actually uses — not one `app-env` blob handed
  to every pod, so compromising one service doesn't leak every credential in the system. Each pod's
  `envFrom` points at its own Secret, plus a small number of explicit `env:` overrides for keys
  docker-compose.yml itself renames (e.g. `LLM_GATEWAY_API_KEY` from `.env`'s `LITELLM_MASTER_KEY`)
  or that must be a k8s-internal literal (e.g. `KEYCLOAK_JWKS_URL`).
- **`./scenarios` is a `hostPath` volume**, mounted at `/app/scenarios` in every pod that needs
  it — the k8s-native equivalent of docker-compose.yml's read-only bind mount, viable here because
  this is single-node local dev. `make k3s-cluster` bind-mounts the repo's `scenarios/` directory
  into every k3d node at `/scenarios` for this to resolve.
- **Traefik `IngressRoute`/`Middleware` CRDs**, not plain `Ingress` — k3s ships Traefik already,
  and its CRDs let the `Host(...)` rules and the `admin-basicauth` gate (on `admin.keycloak.localhost`
  and `console.objectstore.localhost`) carry over almost verbatim from docker-compose.yml's own
  Traefik labels.
- **`securityContext.runAsNonRoot: true` always needs a numeric `runAsUser` alongside it.**
  The kubelet can't verify "non-root" from a user *name* (`USER app`) — it refuses to start the
  container with `Error: container has runAsNonRoot and image has non-numeric user (app), cannot
  verify user is non-root` (`CreateContainerConfigError`, a different root cause than the
  missing-secret-key version of that status — see the `k3s-deploy-verify` skill). Every
  `services/*/Dockerfile` creates `app` with an explicit `--uid 1000`; `ui-react` runs as
  nginx-unprivileged's UID 101 and Keycloak as its image's own UID 1000. Only
  `postgres`/`qdrant`/`seaweedfs` skip `runAsNonRoot` — their entrypoints need root for
  data-dir `chown` logic. `agui-voice`'s model-cache PVC predates its non-root image, so a
  `cache-ownership` init container `chown`s it once (a no-op afterwards).
- **`ui-react` needs no separate build.** Its backend base URLs are baked in at `docker build` time
  via `VITE_*` args, defaulting to the same `*.localhost` hostnames this cluster's Traefik also
  serves — so the same image `make k3s-build` produces works unchanged. A runtime-injected
  `/config.js` (see `ui-react/src/config.ts`) would only be needed for a cluster using different
  hostnames — out of scope here.
- **Optional Ollama and the one-shot pipeline services are intentionally excluded** from
  `k8s/base/`'s default `k3s-up` — Ollama mirrors compose's own opt-in `profiles: ["ollama"]`
  (add a Deployment/PVC for it yourself if you need the free local LLM fallback here too), and the
  pipeline services are `k8s/jobs/*` applied only via `make k3s-pipeline`, matching their
  one-shot, non-`k3s-up` nature in docker-compose.yml too (`profiles: ["pipeline"]`).
- **Every container sets `resources` (memory requests + limits; CPU requests only, never CPU
  limits — throttling hurts latency more than it saves on one node).** Values come from measured
  idle RSS (`kubectl top pods`) plus headroom, and match `docker-compose.yml`'s `mem_limit`s.
- **The observability stack (`langfuse.yaml`, `mlflow.yaml`) is in the base, always on** — Langfuse v4 needs
  web + worker + ClickHouse, and on a laptop-class node the way to keep that affordable is to reuse
  the existing Postgres (`langfuse`/`mlflow` databases), Valkey (`langfuse:` key prefix) and
  SeaweedFS (`langfuse`/`mlflow` buckets), cap ClickHouse at 1 GiB with a low-memory `config.d`,
  and cap the two Langfuse pods and MLflow too. Expect roughly 1.5–2 GB more resident memory than
  before; on WSL check `.wslconfig`'s memory (see `docs/windows-wsl.md`) before `make k3s-all`.
  Both manifests carry an `ensure-database` init container (idempotent `CREATE DATABASE`) because
  `postgres.yaml`'s init script only ever runs on a fresh volume. `data-platform-manager`'s Role
  additionally lists pods and Deployments/StatefulSets (read-only) so the admin Platform dashboard
  can show readiness/restarts/"stopped", reads the Metrics API for the Health tab's usage tiles, and may scale
  only the optional workloads named in its `resourceNames` (the Start/Stop buttons) — the same
  dashboard works on docker-compose, minus the pod detail, Start/Stop and the usage tiles. The MLflow image is built by
  `make k3s-build` from `infra/mlflow/Dockerfile` (not `services/*` — it isn't a cookiecutter
  service, just the official MLflow with a Postgres driver and boto3 added).
- **SeaweedFS runs with `-master.volumePreallocate=false`** (same in `docker-compose.yml`).
  Without it, `weed server` 3.97 `fallocate()`s 1 GiB per volume and grows 7 volumes per S3
  bucket — one bucket per scenario — so a fresh install "uses" ~70 GB of disk for ~15 MB of
  datasets and models, inside the k3d node's docker volume (and, on WSL, the Windows `.vhdx`).
  A PVC created before this flag still holds that preallocation — the `k3s-deploy-verify` skill's
  Gotcha 7 has the data-preserving reclaim procedure (stop the StatefulSet, shrink-truncate the
  `.dat` files, start it again).
- **App pods wait for their dependencies instead of crash-looping, and use a `startupProbe`.**
  Services connect to Postgres/SeaweedFS/llm-gateway in their FastAPI lifespan; on a cold boot
  those come up in parallel, so each connection goes through `ai_circus_shared.startup.wait_for`
  (polls up to `DEPENDENCY_WAIT_SECONDS`, default 120s) rather than crashing into
  CrashLoopBackOff's 10s/20s/40s backoff. The `startupProbe` (every 2s, 180s budget) gates
  readiness/liveness until the app first answers — so a pod is Ready ~2s after start-up
  finishes instead of after a fixed `initialDelaySeconds`, and a slow cold boot is never
  liveness-killed. Infra StatefulSets poll readiness every 2s too: a Service only routes to a
  pod once it is Ready, so that delay adds directly to every dependent's boot.
