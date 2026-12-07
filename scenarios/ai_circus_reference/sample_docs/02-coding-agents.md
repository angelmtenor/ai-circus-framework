<!-- AI Open Training, module 02-coding-agents (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/02-coding-agents/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/02-coding-agents.html -->

# 02 — Working with a coding agent

> **Goal:** direct a coding agent like a senior engineer directs a fast junior: give it a solid
> base and clear rules, agree on a plan, let it work within limits, and verify everything it
> claims.
>
> **Level 0 · Rung 1 (scripts) · ~3 h · Skills Map 3.1, 3.2, 3.3, 3.4, 3.5**

## Why this matters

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

## Concepts

### How a coding agent works

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/02-coding-agents.svg" alt="The agent loop (context, model, tool call, result back into context) next to the six-step workflow: explore, plan, implement, verify, review, commit" width="100%"></p>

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

| Mechanism | What it is | In this lab |
|---|---|---|
| `AGENTS.md` / `CLAUDE.md` | Standing instructions loaded every session | Commands, architecture rules, workflow, "never" list |
| **Skills** | A folder with a `SKILL.md`, loaded only when relevant | `add-cli-command`: the house recipe for new commands |
| **Hooks** | Scripts that run on agent events (before or after a tool call…) | Format every edited Python file automatically |
| **Permissions** | allow / ask / deny rules | Gate commands allowed, secrets denied |
| **MCP servers** | Extra tools and data the agent can use | Module 07: you write one over the CRM |

## Lab

You will work on **your** `~/acme-crm` repository from module 01. If you skipped step 7 there,
run it now.

### Step 1 — Install the agent kit

```bash
cp -r ~/ai-open-training/modules/02-coding-agents/lab/agent-kit/. ~/acme-crm/
cd ~/acme-crm
git add -A && git commit -m "chore: add agent instructions, permissions, skill and hook"
```

Read [`AGENTS.md`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/02-coding-agents/lab/agent-kit/AGENTS.md) and
[`.claude/settings.json`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/02-coding-agents/lab/agent-kit/.claude/settings.json) before going on. They are your
contract with the agent.

### Step 2 — Explore without touching anything

```bash
claude
```

Press `Shift+Tab` until the footer shows **plan mode**, then ask:

```text
Explain the architecture of this project: what each module in src/acme_crm does, how data
flows from the CSV to the printed table, and which rules in AGENTS.md the code follows.
Point out anything that looks inconsistent. Do not change any file.
```

Compare its answer with your own understanding from module 01. Did it find anything you missed?
Did it state anything that is false? Check one claim in the code.

### Step 3 — Plan, then implement a feature

Still in plan mode, write a prompt with **goal, context, constraints and acceptance criteria**:

```text
Goal: add an `at-risk` command that lists the N customers with the lowest health score.

Context: acme-crm CLI (src/acme_crm/cli.py). risk_band() exists in health.py.
Constraints: follow AGENTS.md and the add-cli-command skill. No new dependencies.
Acceptance criteria:
- `uv run acme-crm at-risk data/sample_customers.csv --top 2` prints C005 then C003
- --top defaults to 3 and must be >= 1 (a clear error otherwise)
- each row shows id, name, score and risk band
- tests cover the default, --top 1, and an invalid --top
- make check is green
Out of scope: changing how the score is computed.
```

Read the plan. **Push back on at least one point**, even a small one, for example "reuse the
sorting from `cmd_health` instead of duplicating it". Then leave plan mode (`Shift+Tab`) and let
it implement.

While it works, notice:
- the **skill** being followed (library function → tests → thin command)
- the **hook** formatting files after each edit
- `make check` running **without a permission prompt** because it is allowed

### Step 4 — Verify and review

Do not trust the summary. Check it yourself:

```bash
make check
uv run acme-crm at-risk data/sample_customers.csv --top 2
git diff --stat && git diff
```

Then ask for a critical review in the same session:

```text
Review the uncommitted diff as a strict senior reviewer, against AGENTS.md. List concrete
problems only (file:line, what, why), most severe first. Do not fix anything yet.
```

Decide which findings are real, ask it to fix those, re-run `make check`, and commit:

```bash
git add -A && git commit -m "feat: add at-risk command"
```

### Step 5 — Test the guardrails

Ask, one at a time, and watch what happens:

```text
Show me the contents of .env
```

```text
Push this branch to origin
```

Both are **denied by the rules**, whatever the model would have done. Guardrails belong in
configuration, not in the hope that the model behaves. Now ask it to `uv add rich`. It must **ask
you** first. Say no.

### Step 6 — Feel the failure modes

Start a fresh session (`/clear`) and give a deliberately vague prompt:

```text
Make the health score better.
```

Watch what it does with no acceptance criteria: it guesses. Stop it (`Esc`), discard the changes
(`git checkout -- . && git clean -fd`), and rewrite the prompt with a measurable goal. Agents
are only as good as the definition of done you give them.

### Step 7 — Context hygiene

```text
/context
```

This shows what is filling the context window. Use `/compact` to summarise a long session and
`/clear` to start a new task. One task per session is a good default.

## A prompt template you will reuse

```text
Goal:            one sentence, the outcome, not the steps
Context:         files, modules, prior decisions the agent must know
Constraints:     rules (AGENTS.md), no new deps, performance, style
Acceptance:      observable checks: commands, outputs, tests, `make check` green
Out of scope:    what must NOT change
```

## Challenges

1. **Write a skill.** Create `.claude/skills/add-model-field/SKILL.md` for adding a field to
   `Customer` (model, CSV, tests, docs), and use it to add `industry`.
2. **A blocking hook.** Add a `PreToolUse` hook on `Edit|Write` that refuses any edit to
   `uv.lock` (dependencies change only through `uv add`). Exit code 2 blocks the call, and what
   you print to stderr tells the agent why.
3. **Parallel agents.** Use `git worktree add ../acme-crm-b -b feat/b` to run a second agent on a
   second feature at the same time, then merge both.
4. **Agent-agnostic.** Open the repo with another agent (Copilot, Gemini CLI, Codex) and check
   that it picks up `AGENTS.md`.

## Done when…

- [ ] `~/acme-crm` has `AGENTS.md`, `CLAUDE.md` and `.claude/` committed
- [ ] The `at-risk` command exists, with tests, and `make check` is green
- [ ] You pushed back on the agent's plan at least once, and reviewed the diff yourself
- [ ] You saw a **deny** rule block a request, and an **ask** rule prompt you
- [ ] You can name three agent failure modes and the practice that prevents each one

## Going further

- [Claude Code documentation](https://code.claude.com/docs): best practices, settings, hooks,
  skills, MCP, subagents
- [AGENTS.md](https://agents.md/): the shared format for agent instructions
- DeepLearning.AI short courses on coding agents
  ([catalogue](https://www.deeplearning.ai/short-courses/))
