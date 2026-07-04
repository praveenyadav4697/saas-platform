"""Celery app + task definitions.

Each task is a thin wrapper that opens its own DB session and calls a
service. Tasks are intentionally synchronous-friendly: they use the async
services via `asyncio.run` so we don't have to maintain a separate
async worker.

Schedule is in `celery_app.conf.beat_schedule`.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.db.session import async_session_factory
from app.infrastructure.llm.ollama import OllamaProvider
from app.infrastructure.notifier.composite import CompositeNotifier
from app.infrastructure.notifier.desktop import DesktopNotifier
from app.infrastructure.storage.local import LocalStorage
from app.repositories.sql import (
    SqlApplicationRepository,
    SqlJobRepository,
    SqlJobSourceRepository,
    SqlMatchRepository,
    SqlNotificationRepository,
    SqlPreferencesRepository,
    SqlProfileRepository,
)

celery = Celery(
    "career_agent",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.celery_app"],
)
celery.conf.timezone = "UTC"
celery.conf.beat_schedule = {
    "poll-every-job-source-every-30-min": {
        "task": "app.workers.celery_app.poll_all_sources",
        "schedule": crontab(minute="*/30"),
    },
    "follow-up-reminders-daily": {
        "task": "app.workers.celery_app.follow_up_reminders",
        "schedule": crontab(hour=9, minute=0),
    },
    "rematch-jobs-daily": {
        "task": "app.workers.celery_app.rematch_pending_jobs",
        "schedule": crontab(hour="*/6"),
    },
}


# ---- helpers ----
def _run(coro):  # noqa: ANN001
    """Run an async coroutine in a fresh event loop (Celery workers are sync)."""
    return asyncio.run(coro)


def _build_services():
    """Construct the service graph for a one-shot task."""
    # Import inside the function to avoid import-time cycles
    from app.services.discovery import DiscoveryService
    from app.services.matching import MatchingService
    from app.services.notification import NotificationService
    from app.services.tracker import TrackerService

    return {
        "session_factory": async_session_factory,
        "llm": OllamaProvider(
            base_url=settings.ollama_base_url,
            chat_model=settings.ollama_chat_model,
            embed_model=settings.ollama_embed_model,
        ),
        "storage": LocalStorage(settings.storage_path),
        "notifier": CompositeNotifier([DesktopNotifier()]),
    }


# ---- tasks ----
@celery.task(name="app.workers.celery_app.poll_all_sources")
def poll_all_sources() -> dict:
    """Poll every enabled job source."""
    configure_logging()
    log = get_logger("worker.poll")
    from app.services.discovery import DiscoveryService

    infra = _build_services()

    async def _run() -> dict:
        results: list[dict] = []
        async with infra["session_factory"]() as s:
            source_repo = SqlJobSourceRepository(s)
            for src in await source_repo.list(enabled_only=True):
                # One short-lived service per source so each gets its own session.
                job_repo = SqlJobRepository(s)
                prefs_repo = SqlPreferencesRepository(s)
                profile_repo = SqlProfileRepository(s)
                match_repo = SqlMatchRepository(s)
                notif_repo = SqlNotificationRepository(s)
                svc = DiscoveryService(
                    source_repo, job_repo, notif_repo, prefs_repo, profile_repo, match_repo, infra["llm"], infra["notifier"]
                )
                try:
                    r = await svc.poll_source(str(src.id))
                    results.append(r)
                except Exception as exc:  # noqa: BLE001
                    log.warning("poll source failed", source=src.name, error=str(exc))
                    results.append({"ok": False, "source": src.name, "error": str(exc)})
        return {"sources": results}

    return _run(_run())


@celery.task(name="app.workers.celery_app.match_job")
def match_job(job_id: str) -> dict:
    """Score a single job. Called after every ingest."""
    configure_logging()
    log = get_logger("worker.match")

    from app.services.matching import MatchingService

    infra = _build_services()

    async def _run() -> dict:
        async with infra["session_factory"]() as s:
            job_repo = SqlJobRepository(s)
            match_repo = SqlMatchRepository(s)
            profile_repo = SqlProfileRepository(s)
            prefs_repo = SqlPreferencesRepository(s)
            svc = MatchingService(profile_repo, prefs_repo, job_repo, match_repo, infra["llm"])
            r = await svc.match_job(job_id)
            return r.model_dump(mode="json") if r else {}

    try:
        return _run(_run())
    except Exception as exc:  # noqa: BLE001
        log.warning("match_job failed", job_id=job_id, error=str(exc))
        return {"error": str(exc)}


@celery.task(name="app.workers.celery_app.tailor_job")
def tailor_job(job_id: str) -> dict:
    from app.services.tailoring import TailoringService

    infra = _build_services()

    async def _run() -> dict:
        async with infra["session_factory"]() as s:
            job_repo = SqlJobRepository(s)
            profile_repo = SqlProfileRepository(s)
            from app.repositories.sql import SqlResumeRepository

            resume_repo = SqlResumeRepository(s)
            svc = TailoringService(profile_repo, job_repo, resume_repo, infra["llm"], infra["storage"])
            return await svc.tailor(job_id)

    return _run(_run())


@celery.task(name="app.workers.celery_app.cover_letter_job")
def cover_letter_job(job_id: str, style: str = "formal") -> dict:
    from app.services.cover_letter import CoverLetterService
    from app.repositories.sql import SqlCoverLetterRepository, SqlResumeRepository

    infra = _build_services()

    async def _run() -> dict:
        async with infra["session_factory"]() as s:
            job_repo = SqlJobRepository(s)
            profile_repo = SqlProfileRepository(s)
            resume_repo = SqlResumeRepository(s)
            letter_repo = SqlCoverLetterRepository(s)
            svc = CoverLetterService(profile_repo, job_repo, resume_repo, letter_repo, infra["llm"], infra["storage"])
            return await svc.generate(job_id, style=style)  # type: ignore[arg-type]

    return _run(_run())


@celery.task(name="app.workers.celery_app.follow_up_reminders")
def follow_up_reminders() -> dict:
    configure_logging()
    log = get_logger("worker.reminders")

    from app.services.notification import NotificationService
    from app.services.tracker import TrackerService

    infra = _build_services()

    async def _run() -> dict:
        async with infra["session_factory"]() as s:
            app_repo = SqlApplicationRepository(s)
            job_repo = SqlJobRepository(s)
            notif_repo = SqlNotificationRepository(s)
            tracker = TrackerService(app_repo, job_repo, notif_repo)
            due = await tracker.list_due_followups()
            notif = NotificationService(notif_repo, infra["notifier"])
            sent = 0
            for item in due:
                try:
                    app = await app_repo.get(__import__("uuid").UUID(item["id"]))
                    if app:
                        await notif.status_change(app, from_state="applied", to_state=app.state.value)
                        sent += 1
                except Exception as exc:  # noqa: BLE001
                    log.warning("reminder send failed", app=item.get("id"), error=str(exc))
            return {"due": len(due), "sent": sent}

    return _run(_run())


@celery.task(name="app.workers.celery_app.rematch_pending_jobs")
def rematch_pending_jobs() -> dict:
    """Re-score jobs that have a match but haven't been matched in 7 days."""
    configure_logging()
    from app.services.matching import MatchingService

    infra = _build_services()

    async def _run() -> dict:
        async with infra["session_factory"]() as s:
            job_repo = SqlJobRepository(s)
            from sqlalchemy import select
            from app.db import models as orm

            cutoff = datetime.now(timezone.utc) - __import__("datetime").timedelta(days=7)
            result = await s.execute(
                select(orm.Job)
                .join(orm.MatchScore, isouter=True)
                .where((orm.MatchScore.id.is_(None)) | (orm.MatchScore.created_at < cutoff))
                .order_by(orm.Job.first_seen_at.desc())
                .limit(100)
            )
            jobs = list(result.scalars().unique().all())
            match_repo = SqlMatchRepository(s)
            profile_repo = SqlProfileRepository(s)
            prefs_repo = SqlPreferencesRepository(s)
            svc = MatchingService(profile_repo, prefs_repo, job_repo, match_repo, infra["llm"])
            count = 0
            for j in jobs:
                try:
                    if await svc.match_job(str(j.id)):
                        count += 1
                except Exception:
                    pass
            return {"re_matched": count}

    return _run(_run())
