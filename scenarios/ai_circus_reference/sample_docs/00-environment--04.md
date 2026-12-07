# 00 — Your development environment - Path A — Windows with WSL (recommended on Windows)

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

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
   [windows/wslconfig.example](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/windows/wslconfig.example) to `C:\Users\<you>\.wslconfig`, adjust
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
