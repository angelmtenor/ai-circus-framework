# 06 — RAG with scripts - Why this matters

Source: AI Open Training, module 06-rag-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/README.md

A model does not know your company's prices, policies or latest changes. **Retrieval-augmented
generation (RAG)** finds the right passages at question time and gives them to the model with the
question. Done carefully, answers are grounded and cite their source. Done carelessly, the model
confidently cites the wrong page.

Most RAG failures are **retrieval** failures: the right passage was never shown to the model. So
this module spends most of its time on retrieval, which you can measure for free, without an LLM.
