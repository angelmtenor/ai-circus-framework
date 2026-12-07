# 02 — Working with a coding agent - Lab

Source: AI Open Training, module 02-coding-agents (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/02-coding-agents/README.md

You will work on **your** `~/acme-crm` repository from module 01. If you skipped step 7 there,
run it now.

### Step 1 — Install the agent kit

```bash
cp -r ~/ai-open-training/modules/02-coding-agents/lab/agent-kit/. ~/acme-crm/
cd ~/acme-crm
git add -A && git commit -m "chore: add agent instructions, permissions, skill and hook"
```

Read [`AGENTS.md`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/02-coding-agents/lab/agent-kit/AGENTS.md) and
[`.claude/settings.json`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/02-coding-agents/lab/agent-kit/.claude/settings.json) before going on. They are your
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
