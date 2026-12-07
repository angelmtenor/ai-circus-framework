# 02 — Working with a coding agent - Concepts

Source: AI Open Training, module 02-coding-agents (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/02-coding-agents/README.md

### How a coding agent works

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/02-coding-agents.svg" alt="The agent loop (context, model, tool call, result back into context) next to the six-step workflow: explore, plan, implement, verify, review, commit" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
        ┌─────────────────────────────────────────────────────────────┐
        │  context: your prompt + AGENTS.md/CLAUDE.md + files it read   │
        └───────────────┬─────────────────────────────────────────────┘
                        ▼
   ┌──────────►  model decides the next step  ───────────┐
   │                                                      ▼
   │                                     tool call: read · search · edit · run
   │                                                      │
   └──────────────  result goes back into context  ◄──────┘
                        (until it decides it is done, or asks you)
```

</details>

Three consequences follow:

1. **It only knows what is in its context.** It does not remember yesterday's session. Conventions
   you never wrote down do not exist for it. `AGENTS.md` fixes that.
2. **Context is finite.** Long sessions fill it with old file contents and logs, and quality drops.
   Start a fresh session per task, and use `/clear` or `/compact` between tasks.
3. **"Done" is whatever it can check.** If `make check` exists and the rules say to run it, the
   agent tests its own work. If not, it declares success on code it never ran.

**Typical failure modes,** so you can spot them: inventing an API that does not exist; changing
more than asked; "fixing" a failing test by weakening it; ignoring a convention that is not
written down; claiming a command passed without running it; going in circles on a bug instead of
asking you.

### The workflow

| Step | You | Agent |
|---|---|---|
| **Explore** | Ask it to read and explain, with no edits | Reads code, summarises, asks questions |
| **Plan** | Review the plan and push back. This is the cheapest place to fix a mistake | Proposes files, steps, tests and risks |
| **Implement** | Watch, interrupt (`Esc`) if it drifts | Writes the test first, then the code, then runs the gate |
| **Verify** | Read the `make check` output yourself | Runs the gate and shows the result |
| **Review** | Read the diff (`git diff`). Ask for a second, critical review | Reviews against `AGENTS.md`, lists problems |
| **Commit** | You decide what is committed | Writes the message if asked |

**When to delegate.** Delegate freely when a change is cheap to verify: tests exist and the diff
is small. Slow down when it is expensive to verify or risky, such as security, data migrations,
anything irreversible, or code nobody can test.

### Autonomy and permissions

Claude Code asks before acting, unless you allow an action in advance. `Shift+Tab` cycles the
modes:

- **default:** asks before edits and commands not already allowed
- **accept edits:** edits files freely, still asks for commands
- **plan mode:** read-only. It explores and proposes a plan, and changes nothing

Rules in `.claude/settings.json` make this precise and shareable with the team. The kit in this
lab **allows** the gate commands, **asks** before adding dependencies or committing, and
**denies** reading `.env`, pushing and `rm -rf`. Personal overrides go in
`.claude/settings.local.json`, which git ignores.

### Customising the agent
