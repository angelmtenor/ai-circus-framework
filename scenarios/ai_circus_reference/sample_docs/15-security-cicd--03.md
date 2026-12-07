# 15 — Security, reliability and CI/CD - Concepts

Source: AI Open Training, module 15-security-cicd (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/README.md

### Who is calling? Tokens from an identity provider

Every service could keep its own users and passwords. Then every service stores passwords, and a
person who leaves must be removed everywhere. Instead, one **identity provider** (here
[Keycloak](https://www.keycloak.org/), open source) knows the users and their roles. It gives out
**tokens**, and the services only check them.

A token is a [JWT](https://jwt.io/introduction): a small JSON document, signed by the identity
provider. Decoded, one of ours looks like this (comments added):

```text
{
  "iss": "http://auth.localhost:8080/realms/acme",   // who signed it (the issuer)
  "aud": "crm-api",                                   // which service it is for (the audience)
  "azp": "crm-web",                                   // which app asked for it
  "preferred_username": "alex",
  "realm_access": {"roles": ["crm-reader"]},
  "exp": 1796389609                                   // valid for 5 minutes
}
```

crm-api checks the signature with the provider's **public** keys (fetched once from its JWKS URL,
then cached), so it does not call Keycloak on every request. It then checks the expiry, the
issuer, the audience and the role. All of it is in
[`servicekit/auth.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/11-microservices/lab/shared/servicekit/src/servicekit/auth.py), about
100 lines, turned on by settings. Modules 11 to 14 run without it.

| Check | Stops |
|---|---|
| signature | a token someone wrote or edited (try it in step 1) |
| `exp` | a stolen token, after 5 minutes |
| `iss` | a token from another identity provider |
| `aud` | a token for another service, replayed against crm-api |
| role `crm-reader` | a real user who has no business in the CRM |

**Authentication** is *who you are* (the valid token). **Authorisation** is *what you may do*
(the roles). A valid token without the role gets 403, not 401.

### Three ways to get a token

| Who | How | OAuth name |
|---|---|---|
| A person in a browser | The app sends them to Keycloak's login page; Keycloak sends back a one-time code; the app swaps it for tokens | authorisation code flow, with PKCE |
| A service calling as itself (crm-mcp, a job) | Its client id and secret, straight to Keycloak's token endpoint | client credentials |
| A service calling *for* a user (web → crm-api) | It passes on the user's token | token forwarding |

The web app does not implement the login flow itself. [oauth2-proxy](https://oauth2-proxy.github.io/oauth2-proxy/)
sits in front of it: no session cookie, no page. It passes the user's token to web in a header,
and web passes it on to crm-api. crm-api then knows **which person** asked, not only which app.

### Secrets: where they live

| Where | Fine for | Visible to |
|---|---|---|
| In the code or a compose file | nothing, ever | everyone who can read the repo, forever (git keeps history) |
| `.env` (git-ignored) | your laptop | you; and `docker inspect` once it is a container's environment |
| A secret **file** (`/run/secrets/…`) | containers | only the process that reads it |
| A secret store (Vault, a cloud key vault, Kubernetes Secrets) | production | whoever the store's rules allow; access is logged |

Environment variables leak easily: `docker inspect`, crash reports, a child process, a debug page
that prints the settings. So the one expensive secret, the LLM key, now reaches the gateway as a
file. Every other secret of this lab is random, made by `make setup`, and written in one place,
the git-ignored `.env`. The Keycloak realm file reads them through `${...}` placeholders.

To catch a secret that slips into git anyway, [gitleaks](https://github.com/gitleaks/gitleaks)
scans the whole history on every push (the repo's `ci.yml` already does this).

### Supply chain: what you did not write
