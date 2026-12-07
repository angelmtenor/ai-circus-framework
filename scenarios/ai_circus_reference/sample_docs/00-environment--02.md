# 00 — Your development environment - Why this matters

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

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

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/00-environment.svg" alt="Your computer runs VS Code and the browser; Linux (WSL, a VM or native Ubuntu) holds the course, uv, Docker, Claude Code and the check script" width="100%"></p>
