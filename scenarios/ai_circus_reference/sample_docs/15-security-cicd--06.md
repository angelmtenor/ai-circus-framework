# 15 — Security, reliability and CI/CD - Lab

Source: AI Open Training, module 15-security-cicd (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/README.md

```bash
cd ~/ai-open-training/modules/15-security-cicd/lab
make setup
make build
```

```text
✓ setup complete — sign in as alex or morgan, password: 3f9c…
```

`make setup` writes `.env` with random secrets and an empty `secrets/anthropic_api_key`. Both
are git-ignored. `make build` rebuilds module 12's images: the services now carry the token
checks. Memory: module 12's core and `ai` profiles, plus about 700 MB for Keycloak.

### Step 0 — Start the secured stack

```bash
make up
make ps
```

```text
✓ http://localhost:8080 (sign-in first) · Keycloak admin: http://auth.localhost:8080/admin
SERVICE       STATE     STATUS
…
keycloak      running   Up 36 seconds (healthy)
…
signin        running   Up 9 seconds
…
web           running   Up 14 seconds (healthy)
```

[`compose.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/lab/compose.yaml) includes module 12's file with
[`compose.security.yaml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/lab/compose.security.yaml) merged on top (the pattern of module 14), and
adds two services: `keycloak` and `signin` (oauth2-proxy). Keycloak starts with the realm
[`keycloak/acme-realm.json`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/lab/keycloak/acme-realm.json): two roles, two people (alex reads,
morgan reads and writes), three clients (`crm-web`, `crm-mcp`, `crm-cli`). The realm file is the
configuration. Keycloak here keeps nothing else, and a restart starts from the file again.

### Step 1 — No token, no data

```bash
curl -i http://api.localhost:8080/customers/C0754
```

```text
HTTP/1.1 401 Unauthorized
Www-Authenticate: Bearer error="invalid_token", error_description="missing bearer token"

{"detail":"missing bearer token"}
```

Get a token as the `crm-cli` client (client credentials) and try again:

```bash
TOKEN=$(make -s token)
curl -s -H "Authorization: Bearer $TOKEN" http://api.localhost:8080/customers/C0754 | head -c 120
```

```text
{"customer_id":"C0754","name":"Novabase Analytics","plan":"business","seats":22,"mrr_eur":606.1,…
```

Read the token. It is only base64, not encrypted: never put a secret in one.

```bash
echo $TOKEN | cut -d. -f2 | base64 -d 2>/dev/null; echo
```

```text
{"exp":1796389609,"iat":1796389309,…,"iss":"http://auth.localhost:8080/realms/acme","aud":"crm-api",
 "sub":"0e7a2a03-…","azp":"crm-cli","realm_access":{"roles":["crm-reader"]},…}
```

Now forge one. Give yourself the `crm-writer` role and a day more, keep the signature:

```bash
FORGED=$(python3 -c "
import base64, json, sys
h, p, s = sys.argv[1].split('.')
claims = json.loads(base64.urlsafe_b64decode(p + '=' * (-len(p) % 4)))
claims['realm_access']['roles'].append('crm-writer'); claims['exp'] += 86400
print(h, base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip('='), s, sep='.')" $TOKEN)
curl -s -H "Authorization: Bearer $FORGED" http://api.localhost:8080/customers/C0754
```

```text
{"detail":"invalid token"}
```

The signature covers every byte of the header and the claims. Only Keycloak's private key can sign
new ones, and it never leaves Keycloak.

The probes and the API description stay open (`/healthz`, `/readyz`, `/docs`, `/openapi.json`):
Docker needs the first two, and none of them holds data.

### Step 2 — Sign in as a person

Open <http://localhost:8080>. You are sent to Keycloak's sign-in page at `auth.localhost`. Sign in
as `alex`, with the password `make setup` printed (`grep DEMO_PASSWORD .env`). Back on the
customer list, the header shows `alex · Sign out`.

What happened, in order:
