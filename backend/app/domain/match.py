"""Match score value object."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal


Priority = Literal["low", "medium", "high"]


class SubScores(BaseModel):
    skill: float = 0.0
    experience: float = 0.0
    technology: float = 0.0
    education: float = 0.0
    domain: float = 0.0
    seniority: float = 0.0
    salary: float = 0.0
    location: float = 0.0
    ats: float = 0.0


class MatchExplanation(BaseModel):
    summary: str
    highlights: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    recommended_next_step: str | None = None


class MatchResult(BaseModel):
    job_id: str
    overall: float  # 0..1
    sub_scores: SubScores
    interview_probability: float  # 0..1
    priority: Priority
    explanation: MatchExplanation
