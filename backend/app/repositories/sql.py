"""SQLAlchemy-backed implementations of the repository protocols.

Each class is a thin wrapper around an AsyncSession. There is no caching or
business logic here — that's `services/`. The protocol-driven design lets
tests substitute in-memory fakes by just declaring a class with the right
methods.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import desc, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models as orm
from app.domain import repositories as proto


# ---- Profile ----
class SqlProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def get(self) -> orm.CandidateProfile | None:
        # We expect a single profile. Pick the most recently created.
        result = await self.s.execute(
            select(orm.CandidateProfile).order_by(desc(orm.CandidateProfile.created_at)).limit(1)
        )
        return result.scalar_one_or_none()

    async def upsert(self, *, full_name: str, email: str, summary: str | None = None) -> orm.CandidateProfile:
        existing = await self.get()
        if existing:
            existing.full_name = full_name
            existing.email = email
            if summary is not None:
                existing.summary = summary
            await self.s.flush()
            return existing
        profile = orm.CandidateProfile(full_name=full_name, email=email, summary=summary)
        self.s.add(profile)
        await self.s.flush()
        # Create default preferences row
        self.s.add(orm.CareerPreferences(profile_id=profile.id, data={}))
        await self.s.flush()
        return profile

    async def set_resume(self, *, raw_text: str, parsed: dict, inferred: dict) -> orm.CandidateProfile:
        profile = await self.get()
        if not profile:
            raise RuntimeError("no candidate profile exists; call upsert first")
        profile.raw_resume_text = raw_text
        profile.parsed_json = parsed
        profile.inferred = inferred
        await self.s.flush()
        return profile


# ---- Preferences ----
class SqlPreferencesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def _ensure_profile(self) -> orm.CandidateProfile:
        prof_repo = SqlProfileRepository(self.s)
        p = await prof_repo.get()
        if not p:
            raise RuntimeError("no candidate profile exists")
        return p

    async def get(self) -> orm.CareerPreferences:
        p = await self._ensure_profile()
        result = await self.s.execute(
            select(orm.CareerPreferences).where(orm.CareerPreferences.profile_id == p.id)
        )
        prefs = result.scalar_one_or_none()
        if not prefs:
            prefs = orm.CareerPreferences(profile_id=p.id, data={})
            self.s.add(prefs)
            await self.s.flush()
        return prefs

    async def update(self, data: dict) -> orm.CareerPreferences:
        prefs = await self.get()
        prefs.data = {**(prefs.data or {}), **data}
        await self.s.flush()
        return prefs


# ---- JobSource ----
class SqlJobSourceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def list(self, *, enabled_only: bool = False) -> list[orm.JobSource]:
        q = select(orm.JobSource).order_by(orm.JobSource.kind, orm.JobSource.name)
        if enabled_only:
            q = q.where(orm.JobSource.enabled.is_(True))
        result = await self.s.execute(q)
        return list(result.scalars().all())

    async def get(self, source_id: uuid.UUID) -> orm.JobSource | None:
        return await self.s.get(orm.JobSource, source_id)

    async def create(self, *, kind: str, name: str, config: dict, enabled: bool = True) -> orm.JobSource:
        src = orm.JobSource(kind=orm.JobSourceKind(kind), name=name, config=config, enabled=enabled)
        self.s.add(src)
        await self.s.flush()
        return src

    async def update(self, source_id: uuid.UUID, **fields) -> orm.JobSource:
        src = await self.get(source_id)
        if not src:
            raise KeyError(f"job source {source_id} not found")
        for k, v in fields.items():
            setattr(src, k, v)
        await self.s.flush()
        return src

    async def delete(self, source_id: uuid.UUID) -> None:
        src = await self.get(source_id)
        if src:
            await self.s.delete(src)
            await self.s.flush()

    async def record_poll(self, source_id: uuid.UUID, *, error: str | None = None) -> None:
        src = await self.get(source_id)
        if not src:
            return
        src.last_polled_at = datetime.utcnow()
        src.last_error = error
        await self.s.flush()


# ---- Job ----
class SqlJobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    @staticmethod
    def _hash(raw_job) -> str:
        import hashlib
        canonical = f"{raw_job.company}|{raw_job.title}|{raw_job.location or ''}|{raw_job.description[:1000]}"
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    async def upsert(self, source_id: uuid.UUID, raw_job) -> orm.Job:
        h = self._hash(raw_job)
        # Try existing
        result = await self.s.execute(
            select(orm.Job).where(
                orm.Job.source_id == source_id, orm.Job.external_id == raw_job.external_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing.last_seen_at = datetime.utcnow()
            existing.hash = h  # body may have changed; hash is informational
            return existing
        job = orm.Job(
            source_id=source_id,
            external_id=raw_job.external_id,
            company=raw_job.company,
            title=raw_job.title,
            location=raw_job.location,
            remote_type=orm.RemoteType(raw_job.remote_type or "unknown"),
            description=raw_job.description,
            url=raw_job.url,
            salary_min=raw_job.salary_min,
            salary_max=raw_job.salary_max,
            raw=raw_job.raw or {},
            hash=h,
        )
        self.s.add(job)
        await self.s.flush()
        return job

    async def get(self, job_id: uuid.UUID) -> orm.Job | None:
        return await self.s.get(orm.Job, job_id)

    async def list(
        self,
        *,
        min_overall: float | None = None,
        priority: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[orm.Job]:
        q = select(orm.Job).join(orm.MatchScore, isouter=True).order_by(desc(orm.Job.first_seen_at))
        if min_overall is not None:
            q = q.where(orm.MatchScore.overall >= min_overall)
        if priority is not None:
            q = q.where(orm.MatchScore.priority == priority)
        q = q.limit(limit).offset(offset)
        result = await self.s.execute(q)
        return list(result.unique().scalars().all())

    async def count(self, *, min_overall: float | None = None, priority: str | None = None) -> int:
        q = select(func.count(orm.Job.id)).join(orm.MatchScore, isouter=True)
        if min_overall is not None:
            q = q.where(orm.MatchScore.overall >= min_overall)
        if priority is not None:
            q = q.where(orm.MatchScore.priority == priority)
        return int((await self.s.execute(q)).scalar_one())

    async def recently_seen(self, since: datetime, *, limit: int = 100) -> list[orm.Job]:
        result = await self.s.execute(
            select(orm.Job).where(orm.Job.first_seen_at >= since).order_by(desc(orm.Job.first_seen_at)).limit(limit)
        )
        return list(result.scalars().all())


# ---- Match ----
class SqlMatchRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def get_for_job(self, job_id: uuid.UUID) -> orm.MatchScore | None:
        result = await self.s.execute(select(orm.MatchScore).where(orm.MatchScore.job_id == job_id))
        return result.scalar_one_or_none()

    async def upsert(self, job_id: uuid.UUID, **fields) -> orm.MatchScore:
        existing = await self.get_for_job(job_id)
        if existing:
            for k, v in fields.items():
                setattr(existing, k, v)
            await self.s.flush()
            return existing
        m = orm.MatchScore(job_id=job_id, **fields)
        self.s.add(m)
        await self.s.flush()
        return m


# ---- ResumeVersion ----
class SqlResumeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def list_versions(self, *, job_id: uuid.UUID | None = None) -> list[orm.ResumeVersion]:
        q = select(orm.ResumeVersion).order_by(desc(orm.ResumeVersion.created_at))
        if job_id is not None:
            q = q.where(orm.ResumeVersion.job_id == job_id)
        result = await self.s.execute(q)
        return list(result.scalars().all())

    async def get(self, version_id: uuid.UUID) -> orm.ResumeVersion | None:
        return await self.s.get(orm.ResumeVersion, version_id)

    async def latest_base(self) -> orm.ResumeVersion | None:
        result = await self.s.execute(
            select(orm.ResumeVersion)
            .where(orm.ResumeVersion.job_id.is_(None))
            .order_by(desc(orm.ResumeVersion.created_at))
            .limit(1)
        )
        return result.scalar_one_or_none()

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
    ) -> orm.ResumeVersion:
        v = orm.ResumeVersion(
            profile_id=profile_id,
            parent_version_id=parent_version_id,
            job_id=job_id,
            label=label,
            body_json=body_json,
            diff_summary=diff_summary,
            ats_score=ats_score,
            pdf_key=pdf_key,
            docx_key=docx_key,
        )
        self.s.add(v)
        await self.s.flush()
        return v


# ---- CoverLetter ----
class SqlCoverLetterRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def list_for_job(self, job_id: uuid.UUID) -> list[orm.CoverLetter]:
        result = await self.s.execute(
            select(orm.CoverLetter).where(orm.CoverLetter.job_id == job_id).order_by(desc(orm.CoverLetter.created_at))
        )
        return list(result.scalars().all())

    async def create(
        self,
        *,
        job_id: uuid.UUID,
        style: str,
        body_md: str,
        pdf_key: str | None,
        docx_key: str | None,
    ) -> orm.CoverLetter:
        c = orm.CoverLetter(job_id=job_id, style=style, body_md=body_md, pdf_key=pdf_key, docx_key=doc_key)
        self.s.add(c)
        await self.s.flush()
        return c


# ---- Application ----
class SqlApplicationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def list(self) -> list[orm.Application]:
        result = await self.s.execute(select(orm.Application).order_by(desc(orm.Application.updated_at)))
        return list(result.scalars().all())

    async def get(self, application_id: uuid.UUID) -> orm.Application | None:
        return await self.s.get(orm.Application, application_id)

    async def for_job(self, job_id: uuid.UUID) -> orm.Application | None:
        result = await self.s.execute(select(orm.Application).where(orm.Application.job_id == job_id))
        return result.scalar_one_or_none()

    async def create(self, *, job_id: uuid.UUID) -> orm.Application:
        a = orm.Application(job_id=job_id)
        self.s.add(a)
        await self.s.flush()
        # initial event
        self.s.add(
            orm.ApplicationEvent(
                application_id=a.id,
                from_state=None,
                to_state=orm.ApplicationState.saved,
                note="created",
            )
        )
        await self.s.flush()
        return a

    async def update(self, application_id: uuid.UUID, **fields) -> orm.Application:
        a = await self.get(application_id)
        if not a:
            raise KeyError(application_id)
        for k, v in fields.items():
            setattr(a, k, v)
        await self.s.flush()
        return a

    async def list_due_for_followup(self, *, now: datetime) -> list[orm.Application]:
        result = await self.s.execute(
            select(orm.Application).where(
                orm.Application.state == orm.ApplicationState.applied,
                orm.Application.follow_up_at.is_not(None),
                orm.Application.follow_up_at <= now,
            )
        )
        return list(result.scalars().all())

    async def log_event(
        self,
        *,
        application_id: uuid.UUID,
        from_state: str | None,
        to_state: str,
        note: str | None = None,
        metadata: dict | None = None,
    ) -> orm.ApplicationEvent:
        e = orm.ApplicationEvent(
            application_id=application_id,
            from_state=orm.ApplicationState(from_state) if from_state else None,
            to_state=orm.ApplicationState(to_state),
            note=note,
            metadata_json=metadata or {},
        )
        self.s.add(e)
        await self.s.flush()
        return e


# ---- InterviewPrep ----
class SqlInterviewPrepRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def get(self, application_id: uuid.UUID) -> orm.InterviewPrep | None:
        result = await self.s.execute(
            select(orm.InterviewPrep).where(orm.InterviewPrep.application_id == application_id)
        )
        return result.scalar_one_or_none()

    async def upsert(self, application_id: uuid.UUID, *, plan_json: dict) -> orm.InterviewPrep:
        existing = await self.get(application_id)
        if existing:
            existing.plan_json = plan_json
            await self.s.flush()
            return existing
        p = orm.InterviewPrep(application_id=application_id, plan_json=plan_json)
        self.s.add(p)
        await self.s.flush()
        return p


# ---- Notification ----
class SqlNotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def record(self, *, kind: str, payload: dict, delivered_via: str, delivered_ok: bool) -> orm.Notification:
        n = orm.Notification(kind=kind, payload=payload, delivered_via=delivered_via, delivered_ok=delivered_ok)
        self.s.add(n)
        await self.s.flush()
        return n

    async def list_recent(self, limit: int = 50) -> list[orm.Notification]:
        result = await self.s.execute(select(orm.Notification).order_by(desc(orm.Notification.created_at)).limit(limit))
        return list(result.scalars().all())
