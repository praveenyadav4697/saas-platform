# Architecture

This document describes the module layout and the request/data flow for the Personal AI Career Agent.

## High-level diagram

```
┌──────────────┐    HTTP    ┌──────────────────────────────────┐
│  Next.js UI  │ ─────────► │  FastAPI (api/)                  │
│  (frontend/) │            │     │                            │
└──────────────┘            │     ▼                            │
                            │  services/  (use cases)          │
                            │     │                            │
                            │     ▼                            │
                            │  domain/    (entities, policies) │
                            │     ▲                            │
                            │     │                            │
                            │  repositories/ (protocols)      │
                            │     │                            │
                            │     ▼                            │
                            │  db/        (SQLAlchemy async)   │
                            │     ▲                            │
                            │     │                            │
                            │  infrastructure/                 │
                            │     llm (Ollama), storage,       │
                            │     scrapers, applicators,       │
                            │     notifier                     │
                            └──────────────────────────────────┘
                                       ▲            ▲
                                       │            │
                              ┌────────┴──┐   ┌─────┴──────┐
                              │  Celery   │   │  PostgreSQL │
                              │  workers  │   │  + Redis   │
                              └───────────┘   └────────────┘
```

## Layering rules

- `api/` may import from `services/` and `schemas/`.
- `services/` may import from `domain/`, `repositories/`, and (through protocols) `infrastructure/`.
- `domain/` imports nothing from this project except stdlib + pydantic.
- `repositories/` implements the protocols declared in `domain/`; concrete SQLAlchemy code lives here.
- `infrastructure/` (LLM, storage, scrapers, applicators, notifier) is wired into `services/` through FastAPI `Depends`.

This keeps the core (`domain/`) free of FastAPI, SQLAlchemy, and LLM SDK details so it can be unit-tested in isolation.

## Data flow: ingest → match → tailor → track

1. A scraper (`infrastructure/scrapers/*.py`) returns `RawJob` records.
2. `services/discovery.py` normalizes them through the LLM and writes `Job` rows (deduped by `(source_id, external_id)`).
3. After insert, a Celery task enqueues `match_job(job_id)`.
4. `services/matching.py` embeds the job + the candidate profile, computes sub-scores, asks the LLM for an explanation, and writes a `MatchScore` row.
5. The user clicks **Tailor resume** on `/jobs`. The API calls `services/tailoring.py`, which rewrites the resume via LLM, renders to PDF + DOCX, and writes a `ResumeVersion` linked to the job.
6. Click **Generate cover letter** → `services/cover_letter.py` produces a `CoverLetter` row.
7. Marking the application state transitions through `services/tracker.py`, which writes an `ApplicationEvent` per change.
8. After `applied`, `services/interview_prep.py` produces the prep plan.

## Why this shape?

- **DDD + Repository pattern** means the matcher can be tested with an in-memory repo; no DB required for unit tests.
- **Celery** keeps discovery polling, matching, and tailoring off the request path.
- **All side effects** (LLM, SMTP, browser) live behind protocols in `infrastructure/` so they can be swapped or faked in tests.
