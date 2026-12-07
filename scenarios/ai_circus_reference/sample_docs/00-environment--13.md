# 00 — Your development environment - Troubleshooting

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

| Symptom | Fix |
|---|---|
| `permission denied … docker.sock` | You are not in the `docker` group yet: open a new terminal (or `newgrp docker`) |
| `Cannot connect to the Docker daemon` | Linux/WSL: `sudo service docker start` · macOS: `colima start` |
| `uv: command not found` right after setup | Open a new terminal: `~/.local/bin` is added to PATH for new shells |
| Everything is slow on WSL | Your files are under `/mnt/c`. Move them to `~/` |
| Corporate network: SSL or certificate errors, or no connection at all | Your network uses a proxy that may inspect TLS: follow [Behind a corporate proxy](#behind-a-corporate-proxy). Never turn verification off |
| WSL uses too much memory | Use [windows/wslconfig.example](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/windows/wslconfig.example) and run `wsl --shutdown` |
