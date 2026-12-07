# 02 — Working with a coding agent - Why this matters

Source: AI Open Training, module 02-coding-agents (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/02-coding-agents/README.md

Coding agents such as Claude Code, Copilot, Codex and Gemini CLI can read a codebase, run
commands, edit files and iterate until tests pass. Used well, they multiply what one engineer can
build. Used badly, they produce large volumes of plausible, unreviewed code.

The difference is almost never the model. It is **the base and the process around it**: the
project structure from module 01, written conventions, a single command that defines "done", and a
human who plans, sets limits and reviews. This module builds that process. You will use it in
every module that follows.

| Skills Map | What you practise here |
|---|---|
| 3.5 Coding agent foundations | How the agent loop works, what context is, how agents fail |
| 3.1 Directing the workflow | Explore → plan → implement → verify → review → commit |
| 3.2 Enabling agent autonomy | Permission modes, allow/ask/deny rules, keeping secrets out |
| 3.3 Reviewing the work | Tests as the contract, diff review, agent-assisted review |
| 3.4 Customizing the agent | `AGENTS.md`/`CLAUDE.md`, skills, hooks, MCP servers |

The lab uses **Claude Code**. Every idea transfers to other agents. `AGENTS.md` in particular is a
shared convention that most of them read.
