# 08 — Evals with scripts - Challenges

Source: AI Open Training, module 08-evals-scripts (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/08-evals-scripts/README.md

1. **Judge the judge.** Label `faithful` yourself for 10 RAG answers (`output/last_run.json`).
   How often does the judge agree? Improve the rubric in [`judge.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/08-evals-scripts/lab/src/crm_evals/judge.py)
   until it agrees on at least 9 of 10.
2. **A separate judge.** Set `EVAL_JUDGE_MODEL` to a different model than the one being tested.
   Do the faithfulness scores change?
3. **Regression cases.** Add the three hardest failures you saw to the golden sets, with a comment
   saying why each one is there.
4. **Course Copilot evals.** Add a RAG suite for the `course_docs` scenario, with five questions
   about this training.
