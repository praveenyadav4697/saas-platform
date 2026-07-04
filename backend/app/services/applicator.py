"""Application assistant.

Two modes:
- Prepare-only (default): builds an `ApplicationPackage` and surfaces it in
  the dashboard for human review.
- Auto-apply (`AUTO_APPLY_ENABLED=true`): delegates to a per-platform
  applicator in `infrastructure/applicators/`.

This service is the *router* — it picks the right applicator based on the
job's source. It does not talk to platforms directly.
"""

from __future__ import annotations

import uuid

from app.core.config import settings
from app.core.logging import get_logger
from app.domain.repositories import (
    ApplicationRepository,
    CoverLetterRepository,
    JobRepository,
    ResumeRepository,
)
from app.infrastructure.applicators.base import ApplicationPackage, SubmissionResult

log = get_logger("services.applicator")


class ApplicatorService:
    def __init__(
        self,
        jobs: JobRepository,
        apps: ApplicationRepository,
        resumes: ResumeRepository,
        letters: CoverLetterRepository,
    ) -> None:
        self.jobs = jobs
        self.apps = apps
        self.resumes = resumes
        self.letters = letters

    async def build_package(self, job_id: str) -> dict:
        """Assemble the latest tailored resume + cover letter + suggested answers."""
        job_uuid = uuid.UUID(job_id)
        job = await self.jobs.get(job_uuid)
        if not job:
            raise KeyError(job_id)

        versions = await self.resumes.list_versions(job_id=job_uuid)
        tailored = next((v for v in versions if v.job_id == job_uuid), None)
        letters = await self.letters.list_for_job(job_uuid)
        letter = letters[0] if letters else None

        answers = await self._suggest_answers(job)

        pkg = ApplicationPackage(
            job_id=job_id,
            resume_pdf_key=tailored.pdf_key if tailored else None,
            cover_letter_md=letter.body_md if letter else None,
            suggested_answers=answers,
        )
        return {
            "package": pkg.model_dump(),
            "auto_apply_authorized": settings.auto_apply_authorized,
            "auto_apply_enabled": settings.auto_apply_enabled,
            "playwright_enabled": settings.scraper_playwright_enabled,
        }

    async def submit(self, application_id: str) -> dict:
        if not settings.auto_apply_authorized:
            raise PermissionError("auto-apply is not enabled — see AUTO_APPLY_* in .env")

        from app.infrastructure.applicators.registry import applicator_for_job

        a = await self.apps.get(uuid.UUID(application_id))
        if not a:
            raise KeyError(application_id)
        job = await self.jobs.get(a.job_id)
        applicator = applicator_for_job(job)
        if applicator is None:
            raise RuntimeError("no applicator available for this job source")
        if not applicator.policy_allowed:
            raise PermissionError(f"applicator {applicator.name} refuses to submit (policy)")

        versions = await self.resumes.list_versions(job_id=a.job_id)
        tailored = next((v for v in versions if v.job_id == a.job_id), None)
        letters = await self.letters.list_for_job(a.job_id)
        letter = letters[0] if letters else None
        pkg = ApplicationPackage(
            job_id=str(a.job_id),
            resume_pdf_key=tailored.pdf_key if tailored else None,
            cover_letter_md=letter.body_md if letter else None,
            suggested_answers={},
        )
        result: SubmissionResult = await applicator.submit(application=a, package=pkg)
        await self.apps.update(a.id, external_ref=result.external_ref, submitted_at=result.submitted_at)
        return result.model_dump()

    @staticmethod
    async def _suggest_answers(job) -> dict[str, str]:
        """Common application questions answered from the candidate's resume."""
        # Kept deterministic; a richer version would use the LLM per question.
        return {
            "why_this_company": (
                f"I'm excited about {job.company}'s work in {job.title}. "
                f"My experience with the stack described in the role maps directly to the team's goals."
            ),
            "years_of_experience": "See resume",
            "work_authorization": "Authorized to work without sponsorship",
        }
