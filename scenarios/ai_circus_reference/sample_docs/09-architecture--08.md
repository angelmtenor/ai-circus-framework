# 09 — Architecture: from scripts to a system - Challenges

Source: AI Open Training, module 09-architecture (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/README.md

1. **Argue the opposite.** Write `architecture-monolith.yaml`: one `copilot` service that owns
   every store, plus the proxy and chat. Check it with `uv run crm-arch --file
   architecture-monolith.yaml check`. Which rules still matter? Write the ADR that would choose it.
2. **An async path.** Add a `scheduler` and a nightly flow that re-scores every customer and
   stores the risk. Which store does the risk live in, and who owns it?
3. **Cost per 1,000 insights.** Using module 05's token numbers, estimate what 1,000 insight
   requests cost with Opus and with Haiku. Add the estimate to the insight flow as a note.
4. **A new rule.** Write a rule that every call from `domain` to `ai` has a fallback, with a test
   that breaks it.
