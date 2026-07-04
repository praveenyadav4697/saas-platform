"""User-configured career preferences.

A single Pydantic model that gets serialized to JSONB in `career_preferences.data`.
The dashboard edits this; the matching engine reads it.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EmploymentType = Literal["full_time", "part_time", "contract", "internship"]


class Preferences(BaseModel):
    preferred_titles: list[str] = Field(default_factory=list)
    preferred_technologies: list[str] = Field(default_factory=list)
    preferred_companies: list[str] = Field(default_factory=list)
    preferred_industries: list[str] = Field(default_factory=list)
    preferred_countries: list[str] = Field(default_factory=list)
    preferred_cities: list[str] = Field(default_factory=list)
    remote: Literal["any", "remote", "hybrid", "onsite"] = "any"
    min_salary: int | None = None
    employment_type: EmploymentType = "full_time"
    notice_period_days: int | None = None
    visa_requirements: str | None = None
    excluded_companies: list[str] = Field(default_factory=list)
    excluded_roles: list[str] = Field(default_factory=list)
    min_match_score: float = 0.5
    daily_application_target: int = 3

    # Matching weights — sum is informational only; we normalize at compute time.
    weights: dict[str, float] = Field(
        default_factory=lambda: {
            "skill": 0.25,
            "experience": 0.15,
            "technology": 0.15,
            "education": 0.05,
            "domain": 0.10,
            "seniority": 0.10,
            "salary": 0.05,
            "location": 0.05,
            "ats": 0.10,
        }
    )
