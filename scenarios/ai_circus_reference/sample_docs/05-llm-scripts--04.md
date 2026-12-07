# 05 — LLM foundations with scripts - Lab

Source: AI Open Training, module 05-llm-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/README.md

```bash
cd ~/ai-open-training/modules/05-llm-scripts/lab
make setup          # creates .env from .env.example
```

Open `.env` and choose **one** option:

- **Claude API:** paste your key after `ANTHROPIC_API_KEY=`. The whole lab costs well under $1
  with the default model, and a few cents with `LLM_MODEL=claude-haiku-5-5`.
- **Ollama (free, local):** install it (module 00), run `ollama pull qwen3:4b`, then set
  `LLM_PROVIDER=ollama` and `LLM_MODEL=qwen3:4b`.

The outputs below are examples. **Your text and numbers will differ**: that is the first lesson.

### Step 1 — One call, with its price tag

```bash
make hello
```

```text
Customer churn is the share of customers who stop paying in a given period; it matters because
winning a new customer costs far more than keeping one, so churn quietly caps a SaaS company's growth.

claude-opus-5-5 · 31 in / 118 out tokens · 3.2 s · $0.0025
```

Run it three times. The wording changes each time. Why might output tokens be higher than the
visible text? (Hint: the model can think before answering, and thinking tokens are billed as
output.)

### Step 2 — Structured output

```bash
make summary ID=C0754
```

```json
{
  "customer_id": "C0754",
  "health": "at_risk",
  "summary": "Business plan, 22 seats, €606 MRR. Only a third of seats were active over the last three months, the last NPS was a 6 citing sync problems, and two internal champions left in May and June.",
  "risks": ["33% of seats active", "NPS 6 (detractor): 'Too many sync problems'", "No champion since 2026-06-14"],
  "next_action": "Identify a new main contact and offer an adoption session this week."
}
```

Read [`crm.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/lab/src/crm_llm/crm.py) to see the account brief the model received, and
[`prompts/summary.md`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/lab/prompts/summary.md) for the instructions. Then read `ask_json` in
[`llm.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/lab/src/crm_llm/llm.py): validate, and on failure, retry once with the error.

Compare with module 04: `make predict ID=C0754` there gave the same top reasons (low usage, NPS 6),
from SHAP. **The ML model ranks; the LLM explains and drafts.**

### Step 3 — Draft an email

```bash
make email ID=C0754
```

Check it against [`prompts/email.md`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/lab/prompts/email.md). Does it avoid internal words like
"churn risk" or NPS? Edit the prompt (for example, ask for Spanish or a shorter text) and run it
again. You changed the behaviour without touching Python.

### Step 4 — Tool calling

```bash
make ask Q="How is Novabase Analytics doing, and what should I do this week?"
```

```text
INFO    tool call: find_customers({"query": "Novabase Analytics"})
INFO    tool call: get_account({"customer_id": "C0754"})
Novabase Analytics (C0754) is at risk: only 33% of its 22 seats were active in the last three
months, the last NPS was 6, and both champions have left. This week: find the new main contact
and offer an adoption session.
```

The model chose which tools to call and in which order. Read `ask_with_tools` in
[`assistant.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/lab/src/crm_llm/assistant.py): about 20 lines. Then ask about a company that
does not exist. Does it make one up, or say it found nothing?

### Step 5 — Estimate before you scale

```bash
make cost
```

```text
one summary: claude-opus-5-5 · 1012 in / 402 out tokens · 6.1 s · $0.0121
all 789 active customers: ~$9.55 and ~80 min
```

Measure one, multiply. Now set `LLM_MODEL=claude-haiku-5-5` and run it again. Is the summary
still good enough? Module 08 replaces "looks fine to me" with an evaluation.
