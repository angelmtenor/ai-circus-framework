# 02 — Working with a coding agent - Challenges

Source: AI Open Training, module 02-coding-agents (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/02-coding-agents/README.md

1. **Write a skill.** Create `.claude/skills/add-model-field/SKILL.md` for adding a field to
   `Customer` (model, CSV, tests, docs), and use it to add `industry`.
2. **A blocking hook.** Add a `PreToolUse` hook on `Edit|Write` that refuses any edit to
   `uv.lock` (dependencies change only through `uv add`). Exit code 2 blocks the call, and what
   you print to stderr tells the agent why.
3. **Parallel agents.** Use `git worktree add ../acme-crm-b -b feat/b` to run a second agent on a
   second feature at the same time, then merge both.
4. **Agent-agnostic.** Open the repo with another agent (Copilot, Gemini CLI, Codex) and check
   that it picks up `AGENTS.md`.
