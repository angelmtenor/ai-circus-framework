# 10 — Your first microservice - Challenges

Source: AI Open Training, module 10-first-microservice (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/10-first-microservice/README.md

1. **Pagination and filters.** Add `offset` and `plan` to `GET /customers`. Return the total in an
   `X-Total-Count` header. Update the contract and the tests.
2. **`POST /customers`.** Create a customer with validation: a unique id, a known plan, at least one
   seat. What should the answer be when the id already exists? (Hint: `409`.)
3. **Shrink the image.** 230 MB of the 562 MB are polars and DuckDB, which only the seed job uses.
   Build two targets from one Dockerfile, `seed` and `serve`, and measure the `serve` image.
   Compare with `docker history crm-api:dev`.
4. **Safe retries.** Accept an `Idempotency-Key` header on `POST /tasks`: the same key twice
   returns the first task instead of creating a second one. Why does a client that retries need
   this?
