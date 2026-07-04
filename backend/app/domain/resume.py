"""Resume domain model.

`Resume` is the structured form produced by the parser (LLM-assisted). It is
the input to matching, tailoring, and cover-letter generation. We store both
the raw text and the structured JSON so we can re-render or re-parse later
without re-reading the original PDF.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

Seniority = Literal["intern", "junior", "mid", "senior", "staff", "principal", "manager", "director", "executive"]


class PersonalInfo(BaseModel):
    full_name: str
    email: EmailStr
    phone: str | None = None
    location: str | None = None
    links: list[str] = Field(default_factory=list)  # github, linkedin, portfolio


class ExperienceItem(BaseModel):
    company: str
    title: str
    start: date | None = None
    end: date | None = None  # None = current
    location: str | None = None
    bullets: list[str] = Field(default_factory=list)
    stack: list[str] = Field(default_factory=list)


class EducationItem(BaseModel):
    institution: str
    degree: str | None = None
    field: str | None = None
    start: date | None = None
    end: date | None = None
    gpa: float | None = None


class ProjectItem(BaseModel):
    name: str
    description: str
    link: str | None = None
    stack: list[str] = Field(default_factory=list)


class CertificationItem(BaseModel):
    name: str
    issuer: str | None = None
    issued: date | None = None
    expires: date | None = None


class Resume(BaseModel):
    """Structured resume as extracted by the parser."""

    personal: PersonalInfo
    summary: str = ""
    experience: list[ExperienceItem] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    technical: list[str] = Field(default_factory=list)  # more specific stack items
    projects: list[ProjectItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    certifications: list[CertificationItem] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    awards: list[str] = Field(default_factory=list)
    publications: list[str] = Field(default_factory=list)


class ResumeInference(BaseModel):
    """LLM-derived signals about the candidate. Stored alongside the resume."""

    primary_role: str
    secondary_roles: list[str] = Field(default_factory=list)
    seniority: Seniority
    years_of_experience: float
    preferred_industries: list[str] = Field(default_factory=list)
    domain_expertise: list[str] = Field(default_factory=list)
    core_technologies: list[str] = Field(default_factory=list)
    ats_readiness: float = Field(ge=0, le=1)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    skill_gaps: list[str] = Field(default_factory=list)
