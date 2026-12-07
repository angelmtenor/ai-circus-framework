# 00 — Your development environment - LLM access for the labs (from module 05)

Source: AI Open Training, module 00-environment (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/00-environment/README.md

The LLM labs call a model through an API. Choose one option now, or wait until module 05:

| Option | Cost | Setup |
|---|---|---|
| **Claude API** | Pay per use (a few cents for the whole course with small models) | Create a key at [console.anthropic.com](https://console.anthropic.com) → put it in the lab's `.env` as `ANTHROPIC_API_KEY=…` |
| **Local model with Ollama** | Free, runs on your machine (slower without a GPU) | `curl -fsSL https://ollama.com/install.sh \| sh` (macOS: Brewfile), then `ollama pull` the model named in module 05 |

> 🔐 A Claude subscription for Claude Code and an API key are **separate things**. Never paste a
> key into code or a chat. Keys go in a `.env` file, which git ignores.
