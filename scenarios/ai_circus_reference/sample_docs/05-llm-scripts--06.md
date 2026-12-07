# 05 — LLM foundations with scripts - Challenges

Source: AI Open Training, module 05-llm-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/README.md

1. **Streaming.** Print the email token by token with `client.messages.stream(...)`. When does
   streaming matter for users?
2. **A disk cache.** Cache replies by a hash of (model, system, messages). Run `make cost` twice
   and measure what you saved. When is caching LLM answers wrong?
3. **Citations.** Make the summary say which interactions (by date) each risk comes from.
4. **A third tool.** Add `list_tickets(customer_id)` and ask a question that needs it.
