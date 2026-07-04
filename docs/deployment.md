# Deployment

The default deployment is a single-host Docker Compose stack on your local machine. The application binds to `127.0.0.1` and is intended to be reached only from the host.

## Local development (Docker Compose)

```bash
cp .env.example .env
docker compose up -d
docker compose logs -f ollama-init   # wait for models to pull
open http://localhost:3000
```

Bring it down with `docker compose down`. To wipe the database too, use `docker compose down -v`.

## Local development (without Docker)

You can run the backend directly with a local Postgres + Redis + Ollama install. From the `backend/` directory:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
celery -A app.workers.celery_app.celery worker --loglevel=INFO
celery -A app.workers.celery_app.celery beat --loglevel=INFO
```

For the frontend, from `frontend/`:

```bash
npm install
npm run dev
```

## Production hardening checklist

The default config is appropriate for personal, local use. If you choose to expose this beyond `127.0.0.1`, do **all** of the following:

- [ ] Set a strong `SECRET_KEY` and a real `STORAGE_PATH` on durable, backed-up storage.
- [ ] Move the database to a managed Postgres or a properly backed-up self-hosted instance.
- [ ] Put the whole stack behind a reverse proxy (Caddy / nginx) with TLS (Let's Encrypt).
- [ ] Add HTTP basic auth or a real auth layer (FastAPI has no auth by default in this build).
- [ ] Enable SMTP notifications with a real provider (SES, Postmark, Resend) and watch the `notification` table for failures.
- [ ] If you turn on `SCRAPER_PLAYWRIGHT_ENABLED` or `AUTO_APPLY_ENABLED`, read `docs/scraping-policy.md` first and make sure your legal exposure is acceptable.

## Backups

The only persistent state worth backing up is:

- The Postgres volume (`postgres-data`).
- The `storage/` directory (uploaded resumes, generated PDFs/DOCX).

Example nightly backup with `pg_dump`:

```bash
docker compose exec -T postgres pg_dump -U careeragent careeragent > backup-$(date +%F).sql
```

Restore:

```bash
cat backup-2026-07-04.sql | docker compose exec -T postgres psql -U careeragent careeragent
```

## Where the LLM runs

`ollama` is a service in the compose stack, not a local binary. The backend talks to it over HTTP at `http://ollama:11434`. If you'd rather run Ollama on the host (faster model loads, GPU passthrough), set `OLLAMA_BASE_URL=http://host.docker.internal:11434` (macOS/Windows) or `http://172.17.0.1:11434` (Linux) and remove the `ollama` + `ollama-init` services from the compose file.
