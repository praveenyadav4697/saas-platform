"""Application tracker.

Owns the state machine. Every transition is recorded in `application_event`
so the dashboard can show a timeline and the reminder worker can reason
about timing.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from app.core.logging import get_logger
from app.domain.application import ApplicationState, can_transition
from app.domain.repositories import ApplicationRepository, JobRepository, NotificationRepository

log = get_logger("services.tracker")


class TrackerService:
    def __init__(
        self,
        apps: ApplicationRepository,
        jobs: JobRepository,
        notifications: NotificationRepository,
    ) -> None:
        self.apps = apps
        self.jobs = jobs
        self.notifications = notifications

    async def create_for_job(self, job_id: str) -> dict:
        job_uuid = uuid.UUID(job_id)
        existing = await self.apps.for_job(job_uuid)
        if existing:
            return _to_out(existing, await self.jobs.get(job_uuid))
        app = await self.apps.create(job_id=job_uuid)
        return _to_out(app, await self.jobs.get(job_uuid))

    async def list_all(self) -> list[dict]:
        apps = await self.apps.list()
        out = []
        for a in apps:
            job = await self.jobs.get(a.job_id)
            out.append(_to_out(a, job))
        return out

    async def get(self, application_id: str) -> dict:
        a = await self.apps.get(uuid.UUID(application_id))
        if not a:
            raise KeyError(application_id)
        return _to_out(a, await self.jobs.get(a.job_id))

    async def transition(
        self,
        application_id: str,
        *,
        to_state: str,
        note: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        a = await self.apps.get(uuid.UUID(application_id))
        if not a:
            raise KeyError(application_id)
        target = ApplicationState(to_state)
        if not can_transition(a.state, target):
            raise ValueError(f"illegal transition: {a.state} -> {target}")
        from_state = a.state
        a.state = target
        if target == ApplicationState.applied and a.submitted_at is None:
            a.submitted_at = datetime.now(timezone.utc)
            a.follow_up_at = a.submitted_at + timedelta(days=7)
        await self.apps.update(a.id, state=a.state, submitted_at=a.submitted_at, follow_up_at=a.follow_up_at)
        await self.apps.log_event(
            application_id=a.id,
            from_state=from_state.value,
            to_state=target.value,
            note=note,
            metadata=metadata,
        )
        log.info("application transition", app=str(a.id), **{"from": from_state.value, "to": target.value})
        return _to_out(a, await self.jobs.get(a.job_id))

    async def update_meta(
        self,
        application_id: str,
        *,
        notes: str | None = None,
        external_ref: str | None = None,
        recruiter_contact: dict | None = None,
        follow_up_at: datetime | None = None,
    ) -> dict:
        a = await self.apps.get(uuid.UUID(application_id))
        if not a:
            raise KeyError(application_id)
        if notes is not None:
            a.notes = notes
        if external_ref is not None:
            a.external_ref = external_ref
        if recruiter_contact is not None:
            a.recruiter_contact = recruiter_contact
        if follow_up_at is not None:
            a.follow_up_at = follow_up_at
        await self.apps.update(a.id, notes=a.notes, external_ref=a.external_ref, recruiter_contact=a.recruiter_contact, follow_up_at=a.follow_up_at)
        return _to_out(a, await self.jobs.get(a.job_id))

    async def list_due_followups(self) -> list[dict]:
        apps = await self.apps.list_due_for_followup(now=datetime.now(timezone.utc))
        return [_to_out(a, await self.jobs.get(a.job_id)) for a in apps]


def _to_out(a, job) -> dict:
    job_out = None
    match_overall = None
    match_priority = None
    if job is not None:
        job_out = {
            "id": str(job.id),
            "company": job.company,
            "title": job.title,
            "location": job.location,
            "remote_type": job.remote_type.value if hasattr(job.remote_type, "value") else job.remote_type,
            "url": job.url,
            "salary_min": job.salary_min,
            "salary_max": job.salary_max,
            "description": job.description[:500],
            "first_seen_at": job.first_seen_at.isoformat() if job.first_seen_at else None,
        }
        if job.match is not None:
            match_overall = job.match.overall
            match_priority = job.match.priority
    return {
        "id": str(a.id),
        "job_id": str(a.job_id),
        "state": a.state.value if hasattr(a.state, "value") else a.state,
        "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
        "notes": a.notes,
        "follow_up_at": a.follow_up_at.isoformat() if a.follow_up_at else None,
        "recruiter_contact": a.recruiter_contact,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None,
        "job": job_out,
        "match_overall": match_overall,
        "match_priority": match_priority,
    }
