# 15 — Security, reliability and CI/CD - Challenges

Source: AI Open Training, module 15-security-cicd (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/15-security-cicd/README.md

1. **Role-based access.** `crm-cli` only has `crm-reader`, yet `POST /tasks` with its token
   answers 201. Require `crm-writer` for every request that is not a `GET`, in crm-api. Check that
   alex gets a 403 on "Add task", morgan does not, and crm-mcp (which has both roles) still can.
2. **A nightly backup, and a tested restore.** Add a `backup` job that runs `pg_dump` into a
   volume (or module 13's lake) every night. Then prove it: delete a task, restore the dump into a
   fresh database, and find the task again. Write down how long the restore took.
3. **Fail on HIGH.** Change the pipeline's scan to `severity: HIGH,CRITICAL`. It fails. Fix the
   images until it passes (hint: `apt-get upgrade` in the runtime stage, or a smaller base such as
   a distroless image), and measure what it costs in image size.
4. **Your own attack.** Write a note that gets past all three layers with the gullible model, add
   it to `redteam.yaml`, then add the defence that stops it.
