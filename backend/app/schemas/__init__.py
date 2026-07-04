"""Pydantic API schemas (request/response DTOs).

These are deliberately decoupled from the ORM models so the wire format can
evolve independently of the database. Keep field names snake_case to match
the rest of the API.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---- Profile / Resume ----
class PersonalInfoOut(BaseModel):
    full_name: str
    email: EmailStr
    phone: str | None = None
    location: str | None = None
    links: list[str] = Field(default_factory=list)


class ResumeOut(BaseModel):
    personal: PersonalInfoOut
    summary: str = ""
    skills: list[str] = Field(default_factory=list)
    technical: list[str] = Field(default_factory=list)


class ResumeInferenceOut(BaseModel):
    primary_role: str
    secondary_roles: list[str] = Field(default_factory=list)
    seniority: str
    years_of_experience: float
    core_technologies: list[str] = Field(default_factory=list)
    ats_readiness: float
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    skill_gaps: list[str] = Field(default_factory=list)


class ProfileOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: EmailStr
    summary: str | None = None
    parsed: ResumeOut
    inferred: ResumeInferenceOut
    updated_at: datetime


# ---- Preferences ----
class PreferencesIn(BaseModel):
    preferred_titles: list[str] = Field(default_factory=list)
    preferred_technologies: list[str] = Field(default_factory=list)
    preferred_companies: list[str] = Field(default_factory=list)
    preferred_industries: list[str] = Field(default_factory=list)
    preferred_countries: list[str] = Field(default_factory=list)
    preferred_cities: list[str] = Field(default_factory=list)
    remote: Literal["any", "remote", "hybrid", "onsite"] = "any"
    min_salary: int | None = None
    employment_type: str = "full_time"
    notice_period_days: int | None = None
    visa_requirements: str | None = None
    excluded_companies: list[str] = Field(default_factory=list)
    excluded_roles: list[str] = Field(default_factory=list)
    min_match_score: float = 0.5
    daily_application_target: int = 3


class PreferencesOut(PreferencesIn):
    updated_at: datetime


# ---- Sources ----
class SourceIn(BaseModel):
    kind: Literal["manual", "rss", "greenhouse", "lever", "ashby", "playwright"]
    name: str
    enabled: bool = True
    config: dict[str, Any] = Field(default_factory=dict)


class SourceOut(BaseModel):
    id: uuid.UUID
    kind: str
    name: str
    enabled: bool
    config: dict[str, Any]
    last_polled_at: datetime | None
    last_error: str | None
    model_config = ConfigDict(from_attributes=True)


# ---- Jobs ----
class JobIngestIn(BaseModel):
    """Manual ingest. Provide either `url` or `description` (or both)."""
    url: str | None = None
    description: str | None = None
    company: str | None = None
    title: str | None = None
    location: str | None = None


class JobOut(BaseModel):
    id: uuid.UUID
    company: str
    title: str
    location: str | None
    remote_type: str
    url: str
    salary_min: int | None
    salary_max: int | None
    description: str
    first_seen_at: datetime
    match_overall: float | None = None
    match_priority: str | None = None


class MatchOut(BaseModel):
    overall: float
    sub_scores: dict[str, float]
    interview_probability: float
    priority: str
    explanation: dict[str, Any]


# ---- Resume versions / cover letters ----
class ResumeVersionOut(BaseModel):
    id: uuid.UUID
    label: str
    job_id: uuid.UUID | None
    pdf_url: str | None
    docx_url: str | None
    ats_score: float | None
    diff_summary: dict[str, Any]
    created_at: datetime


class CoverLetterOut(BaseModel):
    id: uuid.UUID
    style: str
    body_md: str
    pdf_url: str | None
    docx_url: str | None
    created_at: datetime


# ---- Applications ----
class ApplicationOut(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    state: str
    submitted_at: datetime | None
    notes: str | None
    follow_up_at: datetime | None
    recruiter_contact: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    job: JobOut | None = None


class ApplicationPatch(BaseModel):
    state: str | None = None
    notes: str | None = None
    external_ref: str | None = None
    recruiter_contact: dict[str, Any] | None = None
    follow_up_at: datetime | None = None


class ApplicationEventOut(BaseModel):
    from_state: str | None
    to_state: str
    note: str | None
    created_at: datetime


# ---- Interview ----
class InterviewPlanOut(BaseModel):
    behavioral: list[dict[str, Any]] = Field(default_factory=list)
    technical: list[dict[str, Any]] = Field(default_factory=list)
    coding: list[dict[str, Any]] = Field(default_factory=list)
    system_design: list[dict[str, Any]] = Field(default_factory=list)
    company_research: list[str] = Field(default_factory=list)
    learning: list[dict[str, Any]] = Field(default_factory=list)


# ---- Dashboard ----
class DashboardSummary(BaseModel):
    total_jobs: int
    total_applications: int
    by_state: dict[str, int]
    high_priority_jobs: int
    interviews_scheduled: int
    offers: int
    rejections: int
    recent_activity: list[dict[str, Any]]
