# 06 — RAG with scripts - Challenges

Source: AI Open Training, module 06-rag-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/06-rag-scripts/README.md

1. **Audience filter.** Add `--audience customer` that removes chunks from articles marked
   *(internal)* before retrieval. Write a test that proves the discount policy can never be cited.
2. **Stop words.** Keyword search matched "money back after signing **up**" to unrelated chunks
   through common words. Drop words such as *my, up, the, after* in `tokenize` and rerun
   `make compare`. Did keyword or hybrid improve?
3. **Add golden questions.** Write five new questions for `acme_crm.yaml`, including two that only
   keyword search can answer (codes, product names). Does the ranking of the three modes change?
4. **The customer's own notes.** Index the interactions of one customer (from module 05's data) as
   a second source and answer "What did Novabase complain about recently?"
