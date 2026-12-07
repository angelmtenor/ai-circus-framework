# 00 — Your development environment - Pick your path

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

| You have… | Do this | Then |
|---|---|---|
| **Windows 10/11** | [Path A — WSL](#path-a--windows-with-wsl-recommended-on-windows) | [Common steps](#common-steps-all-linux-paths) |
| **A Linux PC with Ubuntu** | Nothing extra | [Common steps](#common-steps-all-linux-paths) |
| **A VM** (cloud, on-prem, or local with Multipass) | [Path B — VM](#path-b--a-virtual-machine) | [Common steps](#common-steps-all-linux-paths) |
| **A Mac** | [Path C — macOS](#path-c--macos) | [Verify](#verify) |

**Recommended base:** Ubuntu 26.04 LTS. Ubuntu 24.04 also works, as do most Debian-based systems
with small changes.

**On a company network?** If downloads fail with certificate errors, or nothing gets out without a
proxy, read [Behind a corporate proxy](#behind-a-corporate-proxy) before the common steps.

**Hardware:** 8 GB of RAM is enough for levels 0–1, which use only scripts. For Docker Compose and
Kubernetes (levels 2–3), 16 GB is recommended. Keep at least 30 GB of disk free.

### First: install VS Code on your computer

Install [VS Code](https://code.visualstudio.com/download) on the machine in front of you, which
is your Windows or macOS computer, not the WSL environment or the VM. Then add the extension
that connects it to Linux:

- WSL → [WSL extension](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-wsl)
- VM → [Remote - SSH extension](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-ssh)

Also install the **Python** and **Ruff** extensions. VS Code installs them inside Linux when you
first connect.

---
