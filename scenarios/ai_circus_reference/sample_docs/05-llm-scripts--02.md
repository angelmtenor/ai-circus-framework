# 05 — LLM foundations with scripts - Why this matters

Source: AI Open Training, module 05-llm-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/05-llm-scripts/README.md

An LLM call looks like any other API call, but it has unusual properties. It is **probabilistic**
(the same question can get different answers), **priced per token**, **limited by its context
window**, and it can **follow instructions and ask to call your functions**. Knowing these
mechanics is what separates a demo from a feature you can rely on.

In this module the CRM Copilot learns to talk: summarise an account, draft an email, and answer
questions by looking data up.
