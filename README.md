# Personal AI Career Agent

A production-quality **personal** AI career assistant: it parses your resume, builds a candidate profile, continuously discovers and matches jobs, tailors resumes and cover letters, assists with applications, tracks progress, and prepares interview material — all running locally on your machine.

> **Personal use only.** This is not a commercial SaaS product. The application is bound to `127.0.0.1` and uses a local LLM (Ollama) by default.

---

## Stack

- **Frontend:** Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, SWR
- **Backend:** FastAPI, SQLAlchemy 2 (async), Celery 5, Pydantic v2, Python 3.11
- **Database:** PostgreSQL 16
- **Cache / queue:** Redis 7
- **AI:** Ollama (local LLM + embeddings) — swappable behind an interface
- **Browser automation:** Playwright (gated by config flag)
- **Deployment:** Docker Compose

See `docs/architecture.md` for the full module map and `docs/deployment.md` for the production hardening checklist.

---

## Quickstart

```bash
# 1. Copy env defaults
cp .env.example .env

# 2. Start the full stack (Postgres, Redis, Ollama, backend, worker, beat, frontend)
docker compose up -d

# 3. Wait for the Ollama model pull to finish (logged under the ollama-init service)
docker compose logs -f ollama-init

# 4. Open the app
open http://localhost:3000
```

The backend API (with auto-generated docs) is at `http://localhost:8000/api/docs`.

---

## Workflow

1. **Upload your resume** on `/resume` (PDF or DOCX).
2. The app parses it, extracts structured data, and infers seniority, role, strengths, gaps, ATS readiness.
3. **Configure preferences** on `/settings` — titles, tech, locations, salary, remote, exclusions, minimum match score.
4. **Add job sources** on `/settings` (RSS feeds, Greenhouse/Lever/Ashby tokens, optional Playwright sources).
5. The discovery worker polls enabled sources on a schedule, normalizes jobs, and scores each one against your profile.
6. **High-priority matches** appear on `/jobs`. Open one → click **Tailor resume** → **Generate cover letter**.
7. Mark the application `Interested → Ready → Applied`. The Kanban on `/applications` tracks state.
8. After applying, the app generates a full **interview prep plan** on the application's page.

---

## Feature flags

| Env var | Default | What it does |
| --- | --- | --- |
| `SCRAPER_PLAYWRIGHT_ENABLED` | `false` | Enables the Playwright browser scraper. **ToS risk** — see `docs/scraping-policy.md`. |
| `AUTO_APPLY_ENABLED` | `false` | Enables browser-based application submission. Off by default; requires the `AUTO_APPLY_CONFIRM_PHRASE`. |

Both flags must be explicitly turned on. With them off, the corresponding workers do not start and the UI hides those affordances.

---

## Sample data

`docs/samples/sample-resume.md` is a ready-to-paste resume you can use to test the upload flow. The file is markdown; you can either upload a DOCX/PDF version, or `cat` it into the manual ingest box on `/jobs`.

## Layout

```
backend/    FastAPI app, SQLAlchemy models, Celery workers, scrapers, services
frontend/   Next.js dashboard
docker/     Auxiliary Docker bits
docs/       architecture, deployment, scraping policy
storage/    Generated resumes, cover letters, uploads (gitignored)
```

---

## Development

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q

# frontend
cd frontend
npm install
npm run dev
```

---

## ⚠️ Responsible use

The Playwright scraper and auto-apply features are included because you asked for them, but they are the most likely source of account bans or legal friction. Read `docs/scraping-policy.md` before turning them on. The default config keeps both **off**.
