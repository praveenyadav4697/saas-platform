"""Repository protocols.

Services depend on these protocols, not on SQLAlchemy. The implementations
live in `app.repositories.*`. Tests can supply in-memory fakes that satisfy
the protocol without touching the database.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Protocol, runtime_checkable

from app.db import models as orm


@runtime_checkable
class ProfileRepository(Protocol):
    async def get(self) -> orm.CandidateProfile | None: ...
    async def upsert(self, *, full_name: str, email: str, summary: str | None = None) -> orm.CandidateProfile: ...
    async def set_resume(self, *, raw_text: str, parsed: dict, inferred: dict) -> orm.CandidateProfile: ...


@runtime_checkable
class PreferencesRepository(Protocol):
    async def get(self) -> orm.CareerPreferences: ...
    async def update(self, data: dict) -> orm.CareerPreferences: ...


@runtime_checkable
class JobSourceRepository(Protocol):
    async def list(self, *, enabled_only: bool = False) -> list[orm.JobSource]: ...
    async def get(self, source_id: uuid.UUID) -> orm.JobSource | None: ...
    async def create(self, *, kind: str, name: str, config: dict, enabled: bool = True) -> orm.JobSource: ...
    async def update(self, source_id: uuid.UUID, **fields) -> orm.JobSource: ...
    async def delete(self, source_id: uuid.UUID) -> None: ...
    async def record_poll(self, source_id: uuid.UUID, *, error: str | None = None) -> None: ...


@runtime_checkable
class JobRepository(Protocol):
    async def upsert(self, source_id: uuid.UUID, raw_job) -> orm.Job: ...
    async def get(self, job_id: uuid.UUID) -> orm.Job | None: ...
    async def list(
        self,
        *,
        min_overall: float | None = None,
        priority: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[orm.Job]: ...
    async def count(self, *, min_overall: float | None = None, priority: str | None = None) -> int: ...
    async def recently_seen(self, since: datetime, *, limit: int = 100) -> list[orm.Job]: ...


@runtime_checkable
class MatchRepository(Protocol):
    async def get_for_job(self, job_id: uuid.UUID) -> orm.MatchScore | None: ...
    async def upsert(self, job_id: uuid.UUID, **fields) -> orm.MatchScore: ...


@runtime_checkable
class ResumeRepository(Protocol):
    async def list_versions(self, *, job_id: uuid.UUID | None = None) -> list[orm.ResumeVersion]: ...
    async def get(self, version_id: uuid.UUID) -> orm.ResumeVersion | None: ...
    async def latest_base(self) -> orm.ResumeVersion | None: ...
    async def create(
        self,
        *,
        profile_id: uuid.UUID,
        parent_version_id: uuid.UUID | None,
        job_id: uuid.UUID | None,
        label: str,
        body_json: dict,
        diff_summary: dict,
        ats_score: float | None,
        pdf_key: str | None,
        docx_key: str | None,
    ) -> orm.ResumeVersion: ...


@runtime_checkable
class CoverLetterRepository(Protocol):
    async def list_for_job(self, job_id: uuid.UUID) -> list[orm.CoverLetter]: ...
    async def create(
        self,
        *,
        job_id: uuid.UUID,
        style: str,
        body_md: str,
        pdf_key: str | None,
        docx_key: str | None,
    ) -> orm.CoverLetter: ...


@runtime_checkable
class ApplicationRepository(Protocol):
    async def list(self) -> list[orm.Application]: ...
    async def get(self, application_id: uuid.UUID) -> orm.Application | None: ...
    async def for_job(self, job_id: uuid.UUID) -> orm.Application | None: ...
    async def create(self, *, job_id: uuid.UUID) -> orm.Application: ...
    async def update(self, application_id: uuid.UUID, **fields) -> orm.Application: ...
    async def list_due_for_followup(self, *, now: datetime) -> list[orm.Application]: ...
    async def log_event(
        self,
        *,
        application_id: uuid.UUID,
        from_state: str | None,
        to_state: str,
        note: str | None = None,
        metadata: dict | None = None,
    ) -> orm.ApplicationEvent: ...


@runtime_checkable
class InterviewPrepRepository(Protocol):
    async def get(self, application_id: uuid.UUID) -> orm.InterviewPrep | None: ...
    async def upsert(self, application_id: uuid.UUID, *, plan_json: dict) -> orm.InterviewPrep: ...


@runtime_checkable
class NotificationRepository(Protocol):
    async def record(self, *, kind: str, payload: dict, delivered_via: str, delivered_ok: bool) -> orm.Notification: ...
    async def list_recent(self, limit: int = 50) -> list[orm.Notification]: ...
