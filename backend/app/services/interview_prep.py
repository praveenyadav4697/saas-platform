"""Interview preparation service.

Generates a plan based on the candidate's resume + the job description.
Plan items: behavioral, technical, coding, system design, company research,
and learning recommendations.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.core.logging import get_logger
from app.domain.repositories import (
    ApplicationRepository,
    InterviewPrepRepository,
    JobRepository,
    ProfileRepository,
)
from app.infrastructure.llm.base import LLMProvider

log = get_logger("services.interview_prep")


class InterviewPrepService:
    def __init__(
        self,
        apps: ApplicationRepository,
        jobs: JobRepository,
        profiles: ProfileRepository,
        repo: InterviewPrepRepository,
        llm: LLMProvider,
    ) -> None:
        self.apps = apps
        self.jobs = jobs
        self.profiles = profiles
        self.repo = repo
        self.llm = llm

    async def get_or_generate(self, application_id: str) -> dict:
        a = await self.apps.get(uuid.UUID(application_id))
        if not a:
            raise KeyError(application_id)
        existing = await self.repo.get(a.id)
        if existing:
            return existing.plan_json
        return await self._generate(a)

    async def _generate(self, application) -> dict:
        job = await self.jobs.get(application.job_id)
        profile = await self.profiles.get()
        resume = profile.parsed_json if profile else {}

        plan = await self._build_plan(resume, job)
        saved = await self.repo.upsert(application.id, plan_json=plan)
        return saved.plan_json

    async def _build_plan(self, resume: dict, job) -> dict:
        prompt = (
            "Create a focused interview preparation plan for this candidate + role. "
            "Return JSON with keys: behavioral (array of {question,intent,star_hint}), "
            "technical (array of {question,intent}), coding (array of {title,problem,constraints,language,starter_code}), "
            "system_design (array of {title,problem,key_concepts}), "
            "company_research (array of short topic strings), "
            "learning (array of {skill,reason,resource}). Be specific to the JD.\n\n"
            f"RESUME SUMMARY: {resume.get('summary','')}\n"
            f"SKILLS: {', '.join((resume.get('skills') or [])[:20])}\n"
            f"STACK: {', '.join((resume.get('technical') or [])[:20])}\n\n"
            f"JOB: {job.title} @ {job.company}\n"
            f"JD (first 4000 chars):\n{job.description[:4000]}"
        )
        schema = {
            "type": "object",
            "properties": {
                "behavioral": {"type": "array", "items": {"type": "object"}},
                "technical": {"type": "array", "items": {"type": "object"}},
                "coding": {"type": "array", "items": {"type": "object"}},
                "system_design": {"type": "array", "items": {"type": "object"}},
                "company_research": {"type": "array", "items": {"type": "string"}},
                "learning": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["behavioral", "technical", "coding", "system_design", "company_research", "learning"],
        }
        try:
            out: dict[str, Any] = await self.llm.structured(prompt, schema)
            return out
        except Exception as exc:  # noqa: BLE001
            log.warning("interview plan generation failed", error=str(exc))
            return {
                "behavioral": [],
                "technical": [],
                "coding": [],
                "system_design": [],
                "company_research": [],
                "learning": [],
            }
