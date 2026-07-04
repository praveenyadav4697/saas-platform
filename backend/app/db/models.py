"""SQLAlchemy ORM models for every aggregate.

This is a single file on purpose: at this size it's easier to scan schema
relations when they live together. If the schema grows past ~15 tables we can
split per aggregate without touching the rest of the app (repositories
reference model classes, not tables).
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---- enums ----
class ApplicationState(str, enum.Enum):
    saved = "saved"
    interested = "interested"
    resume_generated = "resume_generated"
    ready = "ready"
    applied = "applied"
    assessment = "assessment"
    interview = "interview"
    offer = "offer"
    rejected = "rejected"
    withdrawn = "withdrawn"


class JobSourceKind(str, enum.Enum):
    manual = "manual"
    rss = "rss"
    greenhouse = "greenhouse"
    lever = "lever"
    ashby = "ashby"
    playwright = "playwright"


class RemoteType(str, enum.Enum):
    unknown = "unknown"
    remote = "remote"
    hybrid = "hybrid"
    onsite = "onsite"


# ---- models ----
class CandidateProfile(Base):
    __tablename__ = "candidate_profile"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    full_name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255))
    summary: Mapped[str | None] = mapped_column(Text, default=None)
    raw_resume_text: Mapped[str | None] = mapped_column(Text, default=None)
    parsed_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    inferred: Mapped[dict] = mapped_column(JSONB, default=dict)  # seniority, yoe, roles, gaps, ats_score
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    preferences: Mapped["CareerPreferences | None"] = relationship(back_populates="profile", uselist=False, cascade="all, delete-orphan")


class CareerPreferences(Base):
    __tablename__ = "career_preferences"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("candidate_profile.id", ondelete="CASCADE"), unique=True)
    # JSON blob of user-controlled preferences. See PreferencesPayload in schemas/.
    data: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    profile: Mapped[CandidateProfile] = relationship(back_populates="preferences")


class JobSource(Base):
    __tablename__ = "job_source"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[JobSourceKind] = mapped_column(SAEnum(JobSourceKind, name="job_source_kind"))
    name: Mapped[str] = mapped_column(String(255))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    config: Mapped[dict] = mapped_column(JSONB, default=dict)  # url, token, selectors, ...
    last_polled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    last_error: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    jobs: Mapped[list["Job"]] = relationship(back_populates="source", cascade="all, delete-orphan")


class Job(Base):
    __tablename__ = "job"
    __table_args__ = (UniqueConstraint("source_id", "external_id", name="uq_job_source_external"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("job_source.id", ondelete="CASCADE"))
    external_id: Mapped[str] = mapped_column(String(255))
    company: Mapped[str] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(255))
    location: Mapped[str | None] = mapped_column(String(255), default=None)
    remote_type: Mapped[RemoteType] = mapped_column(SAEnum(RemoteType, name="remote_type"), default=RemoteType.unknown)
    description: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    salary_min: Mapped[int | None] = mapped_column(Integer, default=None)
    salary_max: Mapped[int | None] = mapped_column(Integer, default=None)
    raw: Mapped[dict] = mapped_column(JSONB, default=dict)
    hash: Mapped[str] = mapped_column(String(64), index=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    source: Mapped[JobSource] = relationship(back_populates="jobs")
    match: Mapped["MatchScore | None"] = relationship(back_populates="job", uselist=False, cascade="all, delete-orphan")
    resume_versions: Mapped[list["ResumeVersion"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    cover_letters: Mapped[list["CoverLetter"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    application: Mapped["Application | None"] = relationship(back_populates="job", uselist=False, cascade="all, delete-orphan")


class MatchScore(Base):
    __tablename__ = "match_score"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("job.id", ondelete="CASCADE"), unique=True)
    overall: Mapped[float] = mapped_column(Float)
    skill: Mapped[float] = mapped_column(Float)
    experience: Mapped[float] = mapped_column(Float)
    technology: Mapped[float] = mapped_column(Float)
    education: Mapped[float] = mapped_column(Float)
    domain: Mapped[float] = mapped_column(Float)
    seniority: Mapped[float] = mapped_column(Float)
    salary: Mapped[float] = mapped_column(Float)
    location: Mapped[float] = mapped_column(Float)
    ats: Mapped[float] = mapped_column(Float)
    interview_probability: Mapped[float] = mapped_column(Float)
    priority: Mapped[str] = mapped_column(String(16))  # low | medium | high
    explanation: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())

    job: Mapped[Job] = relationship(back_populates="match")


class ResumeVersion(Base):
    __tablename__ = "resume_version"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("candidate_profile.id", ondelete="CASCADE"))
    parent_version_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("resume_version.id", ondelete="SET NULL"), default=None)
    job_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("job.id", ondelete="SET NULL"), default=None)
    label: Mapped[str] = mapped_column(String(255))
    pdf_key: Mapped[str | None] = mapped_column(String(512), default=None)
    docx_key: Mapped[str | None] = mapped_column(String(512), default=None)
    diff_summary: Mapped[dict] = mapped_column(JSONB, default=dict)
    ats_score: Mapped[float | None] = mapped_column(Float, default=None)
    body_json: Mapped[dict] = mapped_column(JSONB, default=dict)  # structured resume used for diffing + re-render
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())

    job: Mapped[Job | None] = relationship(back_populates="resume_versions")


class CoverLetter(Base):
    __tablename__ = "cover_letter"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("job.id", ondelete="CASCADE"))
    style: Mapped[str] = mapped_column(String(32))  # formal | conversational | technical | storytelling
    body_md: Mapped[str] = mapped_column(Text)
    pdf_key: Mapped[str | None] = mapped_column(String(512), default=None)
    docx_key: Mapped[str | None] = mapped_column(String(512), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())

    job: Mapped[Job] = relationship(back_populates="cover_letters")


class Application(Base):
    __tablename__ = "application"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("job.id", ondelete="CASCADE"), unique=True)
    state: Mapped[ApplicationState] = mapped_column(SAEnum(ApplicationState, name="application_state"), default=ApplicationState.saved)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    external_ref: Mapped[str | None] = mapped_column(String(255), default=None)
    recruiter_contact: Mapped[dict] = mapped_column(JSONB, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, default=None)
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    job: Mapped[Job] = relationship(back_populates="application")
    events: Mapped[list["ApplicationEvent"]] = relationship(back_populates="application", cascade="all, delete-orphan", order_by="ApplicationEvent.created_at")
    interview_prep: Mapped["InterviewPrep | None"] = relationship(back_populates="application", uselist=False, cascade="all, delete-orphan")


class ApplicationEvent(Base):
    __tablename__ = "application_event"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("application.id", ondelete="CASCADE"))
    from_state: Mapped[ApplicationState | None] = mapped_column(SAEnum(ApplicationState, name="application_state"), default=None)
    to_state: Mapped[ApplicationState] = mapped_column(SAEnum(ApplicationState, name="application_state"))
    note: Mapped[str | None] = mapped_column(Text, default=None)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())

    application: Mapped[Application] = relationship(back_populates="events")


class InterviewPrep(Base):
    __tablename__ = "interview_prep"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("application.id", ondelete="CASCADE"), unique=True)
    plan_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    application: Mapped[Application] = relationship(back_populates="interview_prep")


class Notification(Base):
    __tablename__ = "notification"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    delivered_via: Mapped[str] = mapped_column(String(64))  # desktop | email | composite
    delivered_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, server_default=func.now())
