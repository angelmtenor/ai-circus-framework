# 16 — Infrastructure with Kubernetes - Challenges

Source: AI Open Training, module 16-kubernetes (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/16-kubernetes/README.md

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
