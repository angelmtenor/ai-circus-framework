# 00 — Your development environment - Path C — macOS

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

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
