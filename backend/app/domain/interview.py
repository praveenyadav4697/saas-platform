"""Interview prep plan value object."""

from __future__ import annotations

from pydantic import BaseModel, Field


class QuestionItem(BaseModel):
    question: str
    intent: str | None = None  # what the interviewer is testing
    star_hint: str | None = None  # for behavioral questions


class CodingChallenge(BaseModel):
    title: str
    problem: str
    constraints: list[str] = Field(default_factory=list)
    starter_code: str | None = None
    language: str | None = None


class SystemDesignPrompt(BaseModel):
    title: str
    problem: str
    key_concepts: list[str] = Field(default_factory=list)


class LearningRecommendation(BaseModel):
    skill: str
    reason: str
    resource: str | None = None


class InterviewPlan(BaseModel):
    behavioral: list[QuestionItem] = Field(default_factory=list)
    technical: list[QuestionItem] = Field(default_factory=list)
    coding: list[CodingChallenge] = Field(default_factory=list)
    system_design: list[SystemDesignPrompt] = Field(default_factory=list)
    company_research: list[str] = Field(default_factory=list)
    learning: list[LearningRecommendation] = Field(default_factory=list)
