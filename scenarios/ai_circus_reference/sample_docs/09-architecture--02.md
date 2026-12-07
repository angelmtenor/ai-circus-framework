# 09 — Architecture: from scripts to a system - Why this matters

Source: AI Open Training, module 09-architecture (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/README.md

Up to now each capability was a script. A product needs **boundaries**: what owns the data, what
holds no state, what talks to what, and what happens when a part fails. These choices are cheap to
make on paper and expensive to change in code.

Writing them down also lets people and coding agents follow them. In this module the design is a
YAML file that a program checks, so a broken rule fails like a broken test.
