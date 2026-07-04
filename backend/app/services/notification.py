"""Notifies the user of new high-priority matches.

Wired into the matcher output. Persists every attempt to the `notification`
table so the dashboard can show delivery status.
"""

from __future__ import annotations

import uuid

from app.core.logging import get_logger
from app.domain.repositories import NotificationRepository
from app.infrastructure.notifier.base import Notification, Notifier

log = get_logger("services.notification")


class NotificationService:
    def __init__(self, repo: NotificationRepository, notifier: Notifier) -> None:
        self.repo = repo
        self.notifier = notifier

    async def high_match(self, *, job, match) -> None:
        n = Notification(
            kind="high_match_job",
            subject=f"High match: {job.title} @ {job.company}",
            body=(
                f"Score: {match.overall:.0%}\n"
                f"{(match.explanation or {}).get('summary','')}"
            ),
            metadata={"job_id": str(job.id), "score": match.overall},
        )
        ok = await self.notifier.send(n)
        await self.repo.record(
            kind="high_match_job",
            payload=n.metadata or {},
            delivered_via=getattr(self.notifier, "name", "composite"),
            delivered_ok=ok,
        )

    async def status_change(self, application, from_state: str, to_state: str) -> None:
        job = application.job if hasattr(application, "job") else None
        n = Notification(
            kind="application_status",
            subject=f"Application moved: {from_state} → {to_state}",
            body=f"{job.title} @ {job.company}" if job else "(no job)",
            metadata={"application_id": str(application.id), "from": from_state, "to": to_state},
        )
        ok = await self.notifier.send(n)
        await self.repo.record(
            kind="application_status",
            payload=n.metadata or {},
            delivered_via=getattr(self.notifier, "name", "composite"),
            delivered_ok=ok,
        )

    async def interview_scheduled(self, application) -> None:
        n = Notification(
            kind="interview_scheduled",
            subject="Interview scheduled",
            body=f"Check the application page for prep material.",
            metadata={"application_id": str(application.id)},
        )
        ok = await self.notifier.send(n)
        await self.repo.record(
            kind="interview_scheduled",
            payload=n.metadata or {},
            delivered_via=getattr(self.notifier, "name", "composite"),
            delivered_ok=ok,
        )
