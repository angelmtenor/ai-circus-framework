# 17 — Capstone: shape and ship - Concepts

Source: AI Open Training, module 17-capstone (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/17-capstone/README.md

<p align="center"><img src="https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/docs/img/figures/17-capstone.svg" alt="The build loop from a one-pager through weekly batches, demos to one real user and a build log; beside it, the four rungs, from scripts to Kubernetes" width="100%"></p>

### Problem first

Most failed AI products are good models for a problem nobody had. Before any code, write down:

| Question | A weak answer | A strong answer |
|---|---|---|
| Who has the pain? | "developers" | "the two senior reviewers of the Insights team" |
| Which decision does it support? | "insights about code" | "which of today's changes to review most carefully" |
| How will you know it works? | "users like it" | "reading the top 25% flagged finds 50% of the commits that later needed a fix" |
| What is it compared with? | nothing | "the size rule finds 40%" |

The last row matters most. A model without a **baseline** has no score: 0.5 F1 is great when the
simple rule gets 0.36, and useless when it gets 0.6.

### The one-pager

One page, ten sections: problem, users, decision, success metric, scope (in and **out**), approach,
rung, risks, cost, plan. If it does not fit on a page, the scope is too big. Writing "out" is the
hardest part, and the most useful: every item there is a week you get back.

The kit's `check-brief` reads your brief and points at the gaps anyone will ask about: no number
in the success metric, nothing out of scope, no rung, fewer than three risks, no cost. It cannot
tell you whether the idea is good. It makes sure the conversation about the idea can start.

### The build loop: small, demoable batches

```text
 one-pager ─▶ batch 1: a script, real data, a baseline ─▶ show it to ONE user ─▶ write down what changed
                 ▲                                                                  │
                 └────────── batch 2, 3, …: each one ends with something to show ◀──┘
```

A **batch** is a week or less and ends with a demo, not with "80% done". Show every batch to the
same real person, and write their feedback down the same day in the build log. The rubric grades
the loop, not only the result: "Prototype → MVP in small, demoable batches; feedback used".

### Choosing the rung

| Rung | Choose it when | Module |
|---|---|---|
| 1 Scripts | one user, data in files, results read by a person | 03–08 |
| 2 Local services | a second program must call it (an MCP client, a web page) | 10–11 |
| 3 Docker Compose | several services, a team, one machine | 12–15 |
| 4 Kubernetes | many users, uptime that matters, several machines | 16 |

Start on the lowest rung that meets a **real** need, and climb when a real need appears. Each rung
up costs time to build, to run and to explain. "It might need to scale" is not a need. "Thirty
people use it every morning and it was down twice" is.

### Product decisions

- **Build or buy.** A hosted model, an open-source tool or a SaaS product often beats a week of
  your code. Write down what you did not build, and why.
- **Cost per user.** Tokens × calls × users, plus hosting. Module 05 priced tokens and module 14
  measured them. Know the number before someone asks.
- **Risks.** Data (quality, leakage, privacy), model (wrong answers, bias, prompt injection),
  product (nobody uses it), cost. Name each one, and what you will do about it.

### Communicating and owning it

The demo is ten minutes: the problem in a user's words, the main path live, the metric against the
baseline, one architecture picture, an **honest limitations slide**, and the next step. Saying where
it fails earns more trust than any metric. Ownership means you unblock yourself: you ask early, you
cut scope when the week runs out, and you ship the smaller thing.
