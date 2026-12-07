# 16 — Infrastructure with Kubernetes - Lab

Source: AI Open Training, module 16-kubernetes (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/README.md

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

[`k8s/base/retrain.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/lab/k8s/base/retrain.yaml) is a **CronJob**: every night at 03:00 it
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
