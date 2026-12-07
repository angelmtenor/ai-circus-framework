# 05 — LLM foundations with scripts - Concepts

Source: AI Open Training, module 05-llm-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/README.md

### One call, end to end

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/05-llm-scripts.svg" alt="A sequence between your code and the model: the request, a tool_use reply, your code running the tool, the tool_result, the final answer, then JSON validation; beside it, switching provider and pricing a call" width="100%"></p>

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
anthropic.Anthropic()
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

Prompts live in [`prompts/`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/lab/prompts) as files, under version control, with `$placeholders`
for the data. A prompt change is reviewed and tested like a code change (module 08).
