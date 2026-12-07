# 00 — Your development environment - Behind a corporate proxy

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

- **When it runs**, mount your system's list over the image's and point the tools at it. From
  module 12 on, put this in a `compose.override.yaml` next to the lab's compose file (Compose reads
  it automatically; keep it out of git):

```yaml
  services:
    crm-api:   # repeat for each service that calls out to the internet
      volumes:
        - /etc/ssl/certs/ca-certificates.crt:/etc/ssl/certs/ca-certificates.crt:ro
      environment:
        SSL_CERT_FILE: /etc/ssl/certs/ca-certificates.crt
  ```

- **When it builds** (`uv sync` downloads packages inside the Dockerfile), pass the list as a
  build secret: it is available to that one step and never stored in a layer:

```dockerfile
  RUN --mount=type=secret,id=company_ca,target=/run/secrets/company_ca \
      SSL_CERT_FILE=/run/secrets/company_ca uv sync --frozen --no-dev
  ```

```bash
  docker build --secret id=company_ca,src=/etc/ssl/certs/ca-certificates.crt -t my-image .
  ```

### 4. Check

```bash
curl -sSI https://pypi.org | head -1                                    # HTTP/2 200
uv run --no-project python -c "import urllib.request as u; print(u.urlopen('https://pypi.org').status)"   # 200
docker run --rm hello-world                                             # "Hello from Docker!"
```

If one of them still fails, the error names the tool: find its line in step 2 or 3.

---
