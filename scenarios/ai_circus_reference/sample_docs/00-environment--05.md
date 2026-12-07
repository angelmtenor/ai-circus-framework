# 00 — Your development environment - Path B — A virtual machine

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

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
