# 10 — Your first microservice - Why this matters

Source: AI Open Training, module 10-first-microservice (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/README.md

A script serves one person at one terminal. A **service** serves anyone who can send an HTTP
request: a web page, another service, an agent. Your logic stays the same; only the door changes.

[FastAPI](https://fastapi.tiangolo.com/) turns typed Python functions into that door. It checks
every request, writes the error answers and generates the documentation for you. The container
then packs the service with its exact runtime, so it behaves the same on your laptop, in CI and in
production.

This module builds `crm-api`, the first service of the design from
[module 09](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/09-architecture/README.md):

```text
domain   crm-api      customers, health score, tasks      ← this module
state    crm-db       one SQLite file now, Postgres in module 12; only crm-api touches it
job      seed         module 03's pipeline → the latest gold snapshot → crm-db
```
