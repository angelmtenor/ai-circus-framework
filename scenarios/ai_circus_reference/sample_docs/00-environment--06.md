# 00 — Your development environment - Common steps (all Linux paths)

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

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
