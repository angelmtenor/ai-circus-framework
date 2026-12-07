<!-- AI Open Training, module 00-environment (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/00-environment/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/00-environment.html -->

# 00 — Your development environment

> **Goal:** a Linux development environment with VS Code, uv, Docker and a coding agent, checked by
> one script.
>
> **Level 0 · Rung — · ~2 h · Skills Map 2.5, 3.5**

## Why this matters

Almost every AI system runs in production on Linux, in containers. If you develop on the same
kind of system, "it works on my machine" stops being a problem, because your machine and the
server behave the same way. This module gets you that environment once. Every later module
assumes it.

You need four things:

| Tool | What it is for |
|---|---|
| **Ubuntu 26.04** | The operating system the labs run on: in WSL, a VM, natively, or replaced by macOS |
| **VS Code** | The editor. It runs on your computer and connects to the Linux environment |
| **uv + Docker** | uv manages Python and its packages. Docker runs services in containers (from module 10) |
| **Claude Code** | A coding agent in the terminal. Module 02 teaches you to work with it |

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/00-environment.svg" alt="Your computer runs VS Code and the browser; Linux (WSL, a VM or native Ubuntu) holds the course, uv, Docker, Claude Code and the check script" width="100%"></p>

## Pick your path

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

## Path A — Windows with WSL (recommended on Windows)

WSL (Windows Subsystem for Linux) runs a real Ubuntu next to Windows. Enabling it needs
administrator rights once.

1. Open **PowerShell as Administrator** and list the available distributions:

   ```powershell
   wsl --list --online
   ```

2. Install Ubuntu 26.04. Use the exact name from the list, for example `Ubuntu-26.04`:

   ```powershell
   wsl --install -d Ubuntu-26.04
   ```

   Restart if asked. Ubuntu then opens and asks for a **Linux username and password**. These are
   separate from your Windows account, and `sudo` will ask for this password.

3. *(Recommended)* Limit how much memory WSL can use. Copy
   [windows/wslconfig.example](https://github.com/angelmtenor/ai-open-training/blob/main/modules/00-environment/windows/wslconfig.example) to `C:\Users\<you>\.wslconfig`, adjust
   the values, and run `wsl --shutdown` in PowerShell.

4. Open VS Code, press `F1` and choose **WSL: Connect to WSL**. From now on, use VS Code's
   terminal (`` Ctrl+` ``): it is a Linux terminal.

> ⚠️ **Keep your code in Linux.** Clone repositories under your Linux home (`~/`), not under
> `/mnt/c/...`. Files on the Windows disk are 5–10× slower for git, Python and Docker.

**Docker on WSL.** Install **Docker Engine inside Ubuntu** with the script in the common steps.
It is free and fast, and it behaves like a server. Docker Desktop with WSL integration also works.
If you use it, skip `install_docker.sh`, and check that your organisation's licence allows it.

**Claude Code on Windows** also runs natively in PowerShell. In this course, install it inside WSL
so that the agent works in the same Linux environment as your code.

---

## Path B — A virtual machine

Use this path when your company provides a cloud or on-prem VM, or when you want an isolated
environment.

1. **Create the VM:** Ubuntu 26.04 LTS (minimal or server), 4 vCPUs, 16 GB RAM and 60 GB disk.
   This works on any cloud (AWS, Azure, GCP…), on-prem virtualisation, or locally with
   [Multipass](https://canonical.com/multipass):

   ```bash
   multipass launch 26.04 --name ai-lab --cpus 4 --memory 16G --disk 60G   # see `multipass find`
   ```

2. **Use an SSH key, not a password.** On your computer:

   ```bash
   ssh-keygen -t ed25519 -C "ai-lab"          # press Enter to accept the defaults
   ssh-copy-id <user>@<vm-address>            # or paste ~/.ssh/id_ed25519.pub into your cloud console
   ```

3. Add the VM to `~/.ssh/config` on your computer so that VS Code can find it:

   ```text
   Host ai-lab
       HostName <vm-address>
       User <user>
       IdentityFile ~/.ssh/id_ed25519
   ```

4. In VS Code press `F1` → **Remote-SSH: Connect to Host…** → `ai-lab`.

> 💡 **Web UIs on a VM.** When a lab starts a web app on a port, for example 8000, VS Code
> forwards it automatically, so `http://localhost:8000` works on your computer. Do not open VM
> ports to the internet for these labs.

---

## Common steps (all Linux paths)

Run these in the Linux terminal (WSL, native Ubuntu or the VM).

1. **Get the course:**

   ```bash
   sudo apt-get update && sudo apt-get install -y git
   git clone https://github.com/angelmtenor/ai-open-training.git ~/ai-open-training
   cd ~/ai-open-training/modules/00-environment/scripts
   ```

2. **System packages** (git, make, compilers, Python build tools). Add `--gpu` on a machine
   with an NVIDIA GPU (not on WSL):

   ```bash
   sudo ./setup_sudo.sh
   ```

3. **Docker Engine + Compose** from Docker's official repository:

   ```bash
   sudo ./install_docker.sh
   ```

   Then **close the terminal and open a new one** so that your user can run `docker` without
   `sudo`. On WSL, if the script says systemd is off, follow its hint.

4. **Your user's tools:** uv, Python 3.14, Node.js LTS and Claude Code:

   ```bash
   ./setup_user.sh
   ```

   Open a new terminal afterwards.

5. **Tell git who you are**, if the script warned you:

   ```bash
   git config --global user.name "Your Name"
   git config --global user.email "you@example.com"
   ```

Every script can be run again safely. Each one prints what it does and stops with a clear
message if something fails. Read them: they are short, and reading scripts before running them is
a good habit.

---

## Path C — macOS

macOS is already Unix, so you need no Linux layer for the scripts. Docker still needs a small
Linux VM, and Colima provides one.

1. Install [Homebrew](https://brew.sh) if you don't have it, then the course's tool list:

   ```bash
   git clone https://github.com/angelmtenor/ai-open-training.git ~/ai-open-training
   cd ~/ai-open-training
   brew bundle --file=modules/00-environment/macos/Brewfile
   ```

2. Start the Docker VM. Give it enough memory for the Compose labs:

   ```bash
   colima start --cpu 4 --memory 8 --disk 60
   ```

   You prefer Docker Desktop or OrbStack? Install it instead and remove the Colima lines from the
   Brewfile.

3. Python, Node.js LTS and git defaults:

   ```bash
   ./modules/00-environment/scripts/setup_user.sh --no-claude   # Claude Code came from the Brewfile
   ```

---

## Behind a corporate proxy

Skip this section at home. Many company networks send all traffic through a **proxy**, and some
proxies also **inspect HTTPS**: they open the encrypted traffic and sign it again with the company's
own root certificate (a **CA**). Your browser trusts that CA because IT installed it on Windows or
macOS. Linux, WSL and containers do not know it, so tools fail with `certificate verify failed` or
`self-signed certificate in certificate chain`.

The fix always has two parts: tell each tool **where the proxy is**, and make it **trust the
company CA**. Never switch verification off (`--insecure`, `verify=False`,
`NODE_TLS_REJECT_UNAUTHORIZED=0`): that also lets anyone in the middle read your traffic and your keys.

### 1. Get the proxy address and the root CA

Ask IT for both: the proxy URL (for example `http://proxy.example.com:8080`) and the root CA as a
PEM file, a text file that starts with `-----BEGIN CERTIFICATE-----`. On Windows you can export it
yourself: run `certmgr.msc` → *Trusted Root Certification Authorities* → *Certificates* → right-click
the company's root → *All Tasks* → *Export* → *Base-64 encoded X.509 (.CER)*. Copy the file into
Linux as `company-root-ca.crt` (from WSL, your Windows disk is under `/mnt/c`).

### 2. Linux and WSL

Add the CA to the system's list, which `git`, `curl` and `apt` use:

```bash
sudo cp company-root-ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates        # prints "1 added"
```

Then add these lines to `~/.bashrc` and open a new terminal:

```bash
export HTTP_PROXY=http://proxy.example.com:8080
export HTTPS_PROXY=$HTTP_PROXY
export NO_PROXY=localhost,127.0.0.1,::1,.localhost   # later modules use *.localhost addresses
export http_proxy=$HTTP_PROXY https_proxy=$HTTPS_PROXY no_proxy=$NO_PROXY   # some tools read only lower case
# Tools that carry their own certificate list instead of the system's:
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt   # Python and uv
export REQUESTS_CA_BUNDLE=$SSL_CERT_FILE                   # the requests library
export NODE_EXTRA_CA_CERTS=/usr/local/share/ca-certificates/company-root-ca.crt   # Node.js and Claude Code
```

`apt` (used by `setup_sudo.sh`) runs as root and reads its own setting:

```bash
echo 'Acquire::http::Proxy "http://proxy.example.com:8080"; Acquire::https::Proxy "http://proxy.example.com:8080";' \
  | sudo tee /etc/apt/apt.conf.d/95proxy
```

**On WSL:** with Windows 11's mirrored networking (the course's
[wslconfig.example](https://github.com/angelmtenor/ai-open-training/blob/main/modules/00-environment/windows/wslconfig.example) turns it on), WSL can copy the proxy from Windows'
settings (`autoProxy`, on by default). Run `env | grep -i proxy` before setting it by hand. WSL
never copies certificates: step 2's `update-ca-certificates` is always needed.

### 3. Docker: the engine and your containers

The Docker engine downloads images itself, so it needs the proxy too:

```bash
sudo mkdir -p /etc/systemd/system/docker.service.d
printf '[Service]\nEnvironment="HTTPS_PROXY=http://proxy.example.com:8080" "NO_PROXY=localhost,127.0.0.1"\n' \
  | sudo tee /etc/systemd/system/docker.service.d/http-proxy.conf
sudo systemctl daemon-reload && sudo systemctl restart docker
```

After the restart it also trusts the CA you added in step 2.

Containers are separate machines: they get neither your proxy nor your CA. For the proxy, put it
in `~/.docker/config.json`, and Docker passes it to every build and every container:

```json
{
  "proxies": {
    "default": {
      "httpProxy": "http://proxy.example.com:8080",
      "httpsProxy": "http://proxy.example.com:8080",
      "noProxy": "localhost,127.0.0.1,.localhost"
    }
  }
}
```

For the CA, never copy it into an image you share: the image would only work inside your company.
Give it to the container from outside instead.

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

## Claude Code: sign in

Start it once in any folder and follow the login prompt:

```bash
claude
```

You can sign in with a Claude subscription (Pro/Max/Team/Enterprise) or with an Anthropic Console
account (pay as you go). Run `claude doctor` if something looks wrong. Official setup guide:
[code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup).

> Another coding agent (Copilot, Gemini CLI, Codex…) also works for most of the course. The ideas
> in module 02 apply to all of them, and the repo's `AGENTS.md` convention is shared.

## LLM access for the labs (from module 05)

The LLM labs call a model through an API. Choose one option now, or wait until module 05:

| Option | Cost | Setup |
|---|---|---|
| **Claude API** | Pay per use (a few cents for the whole course with small models) | Create a key at [console.anthropic.com](https://console.anthropic.com) → put it in the lab's `.env` as `ANTHROPIC_API_KEY=…` |
| **Local model with Ollama** | Free, runs on your machine (slower without a GPU) | `curl -fsSL https://ollama.com/install.sh \| sh` (macOS: Brewfile), then `ollama pull` the model named in module 05 |

> 🔐 A Claude subscription for Claude Code and an API key are **separate things**. Never paste a
> key into code or a chat. Keys go in a `.env` file, which git ignores.

## Verify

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

## Troubleshooting

| Symptom | Fix |
|---|---|
| `permission denied … docker.sock` | You are not in the `docker` group yet: open a new terminal (or `newgrp docker`) |
| `Cannot connect to the Docker daemon` | Linux/WSL: `sudo service docker start` · macOS: `colima start` |
| `uv: command not found` right after setup | Open a new terminal: `~/.local/bin` is added to PATH for new shells |
| Everything is slow on WSL | Your files are under `/mnt/c`. Move them to `~/` |
| Corporate network: SSL or certificate errors, or no connection at all | Your network uses a proxy that may inspect TLS: follow [Behind a corporate proxy](#behind-a-corporate-proxy). Never turn verification off |
| WSL uses too much memory | Use [windows/wslconfig.example](https://github.com/angelmtenor/ai-open-training/blob/main/modules/00-environment/windows/wslconfig.example) and run `wsl --shutdown` |

## Challenges

1. Read the three setup scripts and write down one thing each does that you would not have
   thought of.
2. Run `check_env.sh` from `/mnt/c/...` on WSL and read the warning it prints. Why does it
   matter?
3. Open the course folder in VS Code (`code ~/ai-open-training`) and find the bottom-left
   indicator that shows you are connected to WSL or SSH.

## Done when…

- [ ] `check_env.sh` exits with **All required tools are ready**
- [ ] VS Code is connected to your Linux environment, or runs locally on macOS
- [ ] `docker run --rm hello-world` works **without** `sudo`
- [ ] `claude` starts and you are signed in
- [ ] The course repo is cloned in your Linux home, not under `/mnt/c`

## Going further

- [WSL documentation](https://learn.microsoft.com/windows/wsl/) · [Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/) · [uv](https://docs.astral.sh/uv/)
- [VS Code Dev Containers](https://code.visualstudio.com/docs/devcontainers/containers): a fourth
  option where the whole environment is a container. It is more isolated but slower to rebuild.
- [Claude Code docs](https://code.claude.com/docs)
