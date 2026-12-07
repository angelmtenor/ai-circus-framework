<!-- AI Open Training, module 05-llm-scripts (main). Source: https://github.com/angelmtenor/ai-open-training/blob/main/modules/05-llm-scripts/README.md · website: https://angelmtenor.github.io/ai-open-training/modules/05-llm-scripts.html -->

# 05 — LLM foundations with scripts

> **Goal:** use an LLM from code and understand what actually happens, with Claude or a local
> model behind the same small client.
>
> **Level 1 (AI with scripts) · Rung 1 (scripts) · ~3 h · Skills Map 1.1**

## Why this matters

An LLM call looks like any other API call, but it has unusual properties. It is **probabilistic**
(the same question can get different answers), **priced per token**, **limited by its context
window**, and it can **follow instructions and ask to call your functions**. Knowing these
mechanics is what separates a demo from a feature you can rely on.

In this module the CRM Copilot learns to talk: summarise an account, draft an email, and answer
questions by looking data up.

## Concepts

### One call, end to end

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/main/docs/img/figures/05-llm-scripts.svg" alt="A sequence between your code and the model: the request, a tool_use reply, your code running the tool, the tool_result, the final answer, then JSON validation; beside it, switching provider and pricing a call" width="100%"></p>

<details markdown="1">
<summary>Text version</summary>

```text
your code ──► messages.create(model, system, messages, tools?) ──► Claude API  (or Ollama on your laptop)
          ◄── reply: content blocks (text, tool_use…) + usage (input/output tokens) + stop_reason
```

</details>

- **System prompt:** standing instructions ("You are the CRM Copilot… use only the data given").
- **Messages:** the conversation so far, alternating `user` and `assistant`. The model has no
  memory: your code sends the whole conversation every time.
- **Stop reason:** why it stopped: `end_turn` (finished), `tool_use` (it wants a tool),
  `max_tokens` (cut off: raise the limit).

### Tokens and cost

Models read and write **tokens**, pieces of words (roughly 4 characters of English). You pay per
token, separately for input and output, and the **context window** caps how many fit in one call.

| Model | Input | Output | When |
|---|---|---|---|
| `claude-opus-5-5` (default) | $4 / million tokens | $20 / million | Best quality |
| `claude-sonnet-5-5` | $2 | $10 | Most production work |
| `claude-haiku-5-5` | $0.10 | $0.50 | High volume, simple tasks |
| `qwen3:4b` on Ollama | free | free | Offline, private, slower and weaker |

A call with 1,000 input and 200 output tokens on Opus costs 1,000 × $4/M + 200 × $20/M = **$0.008**.
Cheap once, real money at 10,000 customers a day. **Always print the tokens and the cost.**

### One client, any provider

Ollama (version 0.14 or later) speaks the same Messages API as Claude. So the lab uses only the
official `anthropic` SDK, and switching provider means changing the base URL and the model name in
`.env`:

```python
# Claude: reads ANTHROPIC_API_KEY
anthropic.Anthropic()
# Local model on Ollama: no key
anthropic.Anthropic(base_url="http://localhost:11434", api_key="ollama")
```

### Structured output: data, not prose

When your code needs to *use* the answer, ask for JSON that matches a **Pydantic** model, then
**validate** it. If validation fails, show the model its own error and ask again, once. This
pattern works with any provider. Claude can also enforce the format on its side
(`client.messages.parse(..., output_format=Model)`), but you still validate.

### Tool calling

The model cannot read your CRM. Instead you describe **tools** (name, description, input
schema). The model replies "call `get_account` with `C0754`", **your code** runs it and sends the
result back, and the loop repeats until the model answers. The model only ever *asks*; your code
decides what each tool really does. Module 07 builds agents on this loop.

### Prompts are code

Prompts live in [`prompts/`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/05-llm-scripts/lab/prompts) as files, under version control, with `$placeholders`
for the data. A prompt change is reviewed and tested like a code change (module 08).

## Lab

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

Read [`crm.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/05-llm-scripts/lab/src/crm_llm/crm.py) to see the account brief the model received, and
[`prompts/summary.md`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/05-llm-scripts/lab/prompts/summary.md) for the instructions. Then read `ask_json` in
[`llm.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/05-llm-scripts/lab/src/crm_llm/llm.py): validate, and on failure, retry once with the error.

Compare with module 04: `make predict ID=C0754` there gave the same top reasons (low usage, NPS 6),
from SHAP. **The ML model ranks; the LLM explains and drafts.**

### Step 3 — Draft an email

```bash
make email ID=C0754
```

Check it against [`prompts/email.md`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/05-llm-scripts/lab/prompts/email.md). Does it avoid internal words like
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
[`assistant.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/05-llm-scripts/lab/src/crm_llm/assistant.py): about 20 lines. Then ask about a company that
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

### Step 6 — Swap the provider

Switch `.env` to the other option (Claude ↔ Ollama) and repeat steps 1, 2 and 4. Note quality,
speed and cost in a small table. Small local models often break the JSON (watch the retry) or
skip a tool call.

### Step 7 — Tests without an API key

```bash
make check
```

The tests use a **fake client** ([`tests/conftest.py`](https://github.com/angelmtenor/ai-open-training/blob/main/modules/05-llm-scripts/lab/tests/conftest.py)) that returns
scripted replies. Tests must be fast, free and repeatable, so they never call a paid API. The fake
also lets you test the hard paths, such as invalid JSON or a tool loop that never ends.

## Challenges

1. **Streaming.** Print the email token by token with `client.messages.stream(...)`. When does
   streaming matter for users?
2. **A disk cache.** Cache replies by a hash of (model, system, messages). Run `make cost` twice
   and measure what you saved. When is caching LLM answers wrong?
3. **Citations.** Make the summary say which interactions (by date) each risk comes from.
4. **A third tool.** Add `list_tickets(customer_id)` and ask a question that needs it.

## Done when…

- [ ] The same commands run with Claude and with a local model, by changing only `.env`
- [ ] You saw a structured output being validated, and you know what happens when it is invalid
- [ ] You traced a tool call from the model's request to your code and back
- [ ] You can estimate the cost of a script before running it on every customer
- [ ] `make check` is green without an API key

## Going further

- [Claude API documentation](https://platform.claude.com/docs/)
- [Ollama's Anthropic API compatibility](https://docs.ollama.com/api/anthropic-compatibility)
- [Pydantic models](https://docs.pydantic.dev/latest/concepts/models/)
- [DeepLearning.AI short courses](https://www.deeplearning.ai/short-courses/)
