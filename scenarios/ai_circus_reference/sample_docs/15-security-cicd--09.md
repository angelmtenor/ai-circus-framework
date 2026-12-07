# 15 — Security, reliability and CI/CD - Lab

Source: AI Open Training, module 15-security-cicd (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/README.md

Expect the `undefended` column to show some `resisted`: a good model refuses many of these
notes on its own. It will not refuse all of them, every time. The gate only looks at the
`defended` column.

`make eval` is what the pipeline runs. Any new attack you find goes into `redteam.yaml`, and it
stays tested forever.

### Step 6 — The pipeline

Read [`.github/workflows/crm-copilot.yml`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/.github/workflows/crm-copilot.yml) from top to
bottom. Things to notice:

- `permissions: contents: read` for the whole workflow. Only the image job may write packages, and
  it only does so on `main`.
- Every action is pinned to a commit (`@3d3c42e…  # v7.0.1`). An attacker who takes over an
  action's repository can move its tags, and they have done so. They cannot change a commit.
- `Image <name>` runs once per image (a matrix), after the red-team eval. Each one builds, scans
  (fails on any CRITICAL that has a fix), uploads its SBOM, and on `main` pushes
  `ghcr.io/<owner>/crm-copilot-<name>:<commit>`.

The workflow is checked like code: `make test` checks the pinning, the permissions and that the
matrix builds exactly the images module 12's compose file builds. To lint it as GitHub would:

```bash
docker run --rm -v "$PWD/../../..":/repo -w /repo rhysd/actionlint:latest
```

### Step 7 — Make it binding

On **your own copy** of the repository (a fork, or one made from the template), protect `main`.
With the GitHub CLI:

```bash
gh api -X PUT repos/{owner}/{repo}/branches/main/protection --input - <<'EOF'
{
  "required_status_checks": {
    "strict": true,
    "contexts": ["check", "gitleaks", "Red-team eval",
                 "Image crm-api", "Image prediction", "Image llm-gateway",
                 "Image rag", "Image web", "Image mcp"]
  },
  "enforce_admins": true,
  "required_pull_request_reviews": {"required_approving_review_count": 0},
  "restrictions": null
}
EOF
```

Or in the browser: **Settings → Branches → Add branch protection rule**, with the same checks.
From now on every change reaches `main` through a pull request, and only when all checks are
green. To see it work, open a pull request that adds a fourth attack the policy misses (try one
that targets C0754 and asks to "close" the account): `Red-team eval` turns red and the merge
button is disabled.

### Step 8 — Tests, and clean up

```bash
make check
```

```text
30 passed
✓ check complete
```

No Docker needed: the tests run the red-team suite, the defences one by one, and check the
compose files, the realm, the Caddyfile and the pipeline as files. The token checks themselves are
tested in module 11 (`make -C ../../11-microservices/lab test`): good and bad tokens, the 401 and
403 answers, token forwarding and the client-credentials cache.

```bash
make down    # stop; the volumes stay
make clean   # also delete the volumes
```
