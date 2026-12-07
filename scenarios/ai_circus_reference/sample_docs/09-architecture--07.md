# 09 — Architecture: from scripts to a system - Lab

Source: AI Open Training, module 09-architecture (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/README.md

- **Nightly scoring.** Should churn risk be computed on demand (as in the insight flow) or for every
  customer each night and stored? Think about cost, freshness and what happens when `prediction`
  is down.
- **Where the agent runs.** In the chat app, as now, or as a service of our own with the
  guardrails from module 07?

Give at least two options, choose one, and write what would make you change your mind. If your
decision changes the design, change `architecture.yaml` too and run `make design diagram`.

### Step 6 — Ask your coding agent for a review

Start your coding agent in the lab folder and ask:

```text
Review architecture.yaml against the ADRs in docs/adr. List every place where the design
breaks an ADR, misses a health check, timeout or fallback, or leaves a store or secret without
one clear owner. For each finding, say which file and line, and why it matters. Do not edit files.
```

Judge each finding: right, wrong, or a matter of taste? An agent review is a second opinion, not a
verdict. Fix one real finding, then run `make design`.

### Step 7 — Tests

```bash
make check
```

The tests break a copy of the design in each way the rules know, and check that each rule catches
it. One test fails if `docs/architecture.md` or the diagram in this README is out of date.
