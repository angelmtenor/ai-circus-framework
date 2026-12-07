# 15 — Security, reliability and CI/CD - Lab

Source: AI Open Training, module 15-security-cicd (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/README.md

1. `signin` (oauth2-proxy) saw no session cookie and redirected you to Keycloak, with a PKCE
   challenge.
2. You typed your password **into Keycloak**, not into the app. The app never sees it.
3. Keycloak redirected back to `/oauth2/callback` with a one-time code. oauth2-proxy swapped the
   code for tokens (server to server, with its client secret) and set an encrypted cookie.
4. Each page request now reaches `web` with `X-Forwarded-Access-Token`. `web` checks the token and
   sends it on to crm-api, which checks it again.

The same, from a script (it behaves like a browser: cookies and redirects):

```bash
make smoke
```

```text
signed in as alex
customer page: Novabase Analytics, churn risk high
header says: alex · Sign out
```

Two details that matter on a laptop. Browsers send `*.localhost` to your own machine, and they
treat `http://*.localhost` as a secure context, so Keycloak's `Secure` cookies work without HTTPS.
Anywhere else, you need HTTPS, and `OAUTH2_PROXY_COOKIE_SECURE` must be `true`. And the token's
issuer is `http://auth.localhost:8080/...`, the URL the browser uses, while the containers fetch
the keys from `http://keycloak:8080/...`. That is why the settings name both, see
[`compose.security.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/lab/compose.security.yaml).

crm-mcp calls crm-api too. It has no user, so it gets its own token (client credentials,
[`copilot_mcp/crm.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/lab/services/mcp/src/copilot_mcp/crm.py)) and
reuses it until 30 seconds before it expires.

### Step 3 — The key is a file

```bash
docker inspect crm-copilot-llm-gateway-1 --format '{{range .Config.Env}}{{println .}}{{end}}' | grep -ci anthropic
docker compose --profile ai exec llm-gateway ls -l /run/secrets
```

```text
0
-rw-r--r-- 1 1000 1000 0 Dec  4 13:01 anthropic_api_key
```

No key in the environment. It is in `secrets/anthropic_api_key`, mounted read-only at
`/run/secrets/anthropic_api_key`, where the gateway's settings read it (pydantic-settings'
`secrets_dir`). Empty means no key: the fake model. To use Claude, put your key in the file, set
`LLM_PROVIDER=claude` in module 12's `.env`, and `make up`.

Two honest limits. With Compose on one machine, a secret file is a bind mount: the container's
user (uid 10001) must be able to read it, hence `chmod 644`. Kubernetes (module 16) mounts
Secrets with the owner and mode you choose. And Compose does not notice that a secret file's
content changed: after editing it, run `docker compose --profile ai up -d --force-recreate llm-gateway`.

Then scan the repo for secrets, the way `ci.yml` does on every push:

```bash
make secrets-scan
```

```text
INF 12 commits scanned.
INF no leaks found
```

### Step 4 — Scan what you ship

The Python dependencies first:

```bash
make audit
```

```text
Found no known vulnerabilities and no adverse project statuses in 118 packages
```

Then the images, with Trivy. It reports only vulnerabilities that have a fix (`--ignore-unfixed`):
the ones you can act on.

```bash
make scan
```

When we started this module, every image showed the same findings, all from the Debian packages
of the base image:

```text
crm-api            1 CRITICAL     16 HIGH
prediction         1 CRITICAL     16 HIGH
…
```

The base image was pinned by digest months earlier and never updated. The fix was not in our
code: we moved the pin in the two Dockerfiles to the current `python:3.14-slim` digest and rebuilt.
After `make build`:

```text
crm-api           12 HIGH
prediction        12 HIGH
…
```

No CRITICAL left, which is what the pipeline requires. This is the job Dependabot does for you,
once a month ([`.github/dependabot.yml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/.github/dependabot.yml)).

An SBOM of one image:
