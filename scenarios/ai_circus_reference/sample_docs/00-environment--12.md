# 00 — Your development environment - Verify

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

```bash
cd ~/ai-open-training
./modules/00-environment/scripts/check_env.sh
```

Expected result, with your own versions:

```text
AI Open Training — environment check
Platform: Ubuntu 26.04.1 LTS (WSL) · RAM: 16 GB · free disk: 120 GB

Required
  ✓ git              git version 2.53.0
  ✓ make             GNU Make 4.4.1
  ✓ curl             curl 8.18.0
  ✓ uv               uv 0.12.13
  ✓ python (uv)      Python 3.14.7
  ✓ node             v24.11.0
  ✓ docker           Docker version 29.8.0
  ✓ docker compose   5.5.1
  ✓ docker daemon    running, no sudo needed
  ✓ claude           2.x.x (Claude Code)

Optional (needed later)
  ○ gh               optional — GitHub CLI — module 15 (CI/CD)
  ...
All required tools are ready. On to module 01!
```

Items marked `○` are optional and can wait.
