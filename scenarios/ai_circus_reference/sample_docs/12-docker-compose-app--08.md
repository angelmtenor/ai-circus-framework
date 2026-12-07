# 12 — A full app with Docker Compose - Challenges

Source: AI Open Training, module 12-docker-compose-app (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/12-docker-compose-app/README.md

1. **`course_docs` in the UI.** Add a second knowledge-base box (or a scenario selector) on the
   customer page that asks the `course_docs` index.
2. **Back up the database.** `docker compose exec postgres pg_dump -U crm crm > backup.sql`.
   Delete the volume (`make clean`), bring the stack back, restore the backup, and check your
   tasks are still there.
3. **Hot reload in development.** Write a `compose.override.yaml` that mounts the web app's source
   into its container and runs uvicorn with `--reload`. Change a template and refresh the page.
