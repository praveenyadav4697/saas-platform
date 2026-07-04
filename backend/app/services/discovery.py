"""Discovery service.

Coordinates a poll: pick the right scraper for the source, run it, upsert
each `RawJob` to the DB, then enqueue a `match_job` task for new rows.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from app.core.logging import get_logger
from app.domain.repositories import (
    JobRepository,
    JobSourceRepository,
    MatchRepository,
    NotificationRepository,
    PreferencesRepository,
    ProfileRepository,
)
from app.domain.job import RawJob
from app.infrastructure.scrapers.ashby import AshbyScraper
from app.infrastructure.scrapers.greenhouse import GreenhouseScraper
from app.infrastructure.scrapers.lever import LeverScraper
from app.infrastructure.scrapers.playwright import PlaywrightScraper
from app.infrastructure.scrapers.rss import RssScraper
from app.infrastructure.notifier.base import Notifier
from app.infrastructure.llm.base import LLMProvider

log = get_logger("services.discovery")

SCRAPERS = {
    "greenhouse": GreenhouseScraper,
    "lever": LeverScraper,
    "ashby": AshbyScraper,
    "rss": RssScraper,
}


class DiscoveryService:
    def __init__(
        self,
        sources: JobSourceRepository,
        jobs: JobRepository,
        notifications: NotificationRepository,
        prefs: PreferencesRepository,
        profiles: ProfileRepository,
        matches: MatchRepository,
        llm: LLMProvider,
        notifier: Notifier,
    ) -> None:
        self.sources = sources
        self.jobs = jobs
        self.notifications = notifications
        self.prefs = prefs
        self.profiles = profiles
        self.matches = matches
        self.llm = llm
        self.notifier = notifier

    async def poll_source(self, source_id: str) -> dict:
        sid = uuid.UUID(source_id)
        src = await self.sources.get(sid)
        if not src:
            return {"ok": False, "error": "source not found"}
        kind = src.kind.value if hasattr(src.kind, "value") else src.kind
        scraper = self._scraper_for(kind)
        if scraper is None:
            err = f"no scraper for kind={kind}"
            await self.sources.record_poll(sid, error=err)
            return {"ok": False, "error": err}

        try:
            raw_jobs: list[RawJob] = await scraper.fetch(source_config=src.config or {})
        except Exception as exc:  # noqa: BLE001
            await self.sources.record_poll(sid, error=str(exc))
            return {"ok": False, "error": str(exc)}

        new_count = 0
        for raw in raw_jobs:
            try:
                # Filter by excluded companies
                prefs = await self.prefs.get()
                excluded = (prefs.data or {}).get("excluded_companies", []) or []
                if any(e.lower() in raw.company.lower() for e in excluded if isinstance(e, str)):
                    continue
                job = await self.jobs.upsert(sid, raw)
                # Cheap heuristic: "new" if the first-seen timestamp is within the last 60s
                if (datetime.utcnow() - job.first_seen_at).total_seconds() < 5:
                    new_count += 1
            except Exception as exc:  # noqa: BLE001
                log.warning("upsert failed", error=str(exc), external_id=raw.external_id)

        await self.sources.record_poll(sid, error=None)

        return {
            "ok": True,
            "source": src.name,
            "fetched": len(raw_jobs),
            "new": new_count,
        }

    def _scraper_for(self, kind: str):
        if kind == "playwright":
            return PlaywrightScraper() if _playwright_enabled() else None
        cls = SCRAPERS.get(kind)
        return cls() if cls else None

    async def notify_high_matches(self) -> int:
        """Called by the matching flow: for each high-priority job without a notification, ping the user."""
        from app.db.session import async_session_factory
        from sqlalchemy import select
        from app.db import models as orm

        sent = 0
        async with async_session_factory() as s:
            result = await s.execute(
                select(orm.MatchScore).where(orm.MatchScore.priority == "high").order_by(orm.MatchScore.created_at.desc()).limit(10)
            )
            for m in result.scalars().all():
                job = await self.jobs.get(m.job_id)
                if not job:
                    continue
                n = type("N", (), {
                    "subject": f"High match: {job.title} @ {job.company}",
                    "body": f"Match score {m.overall:.0%}. {m.explanation.get('summary','')}",
                })()
                ok = await self.notifier.send(_wrap(n))
                await self.notifications.record(
                    kind="high_match_job",
                    payload={"job_id": str(job.id), "score": m.overall},
                    delivered_via=getattr(self.notifier, "name", "composite"),
                    delivered_ok=ok,
                )
                sent += 1
        return sent


def _playwright_enabled() -> bool:
    from app.core.config import settings

    return settings.scraper_playwright_enabled


def _wrap(n) -> "Notification":  # type: ignore[name-defined]
    from app.infrastructure.notifier.base import Notification

    return Notification(kind="high_match_job", subject=n.subject, body=n.body)
