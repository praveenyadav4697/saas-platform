"""Applicator protocol + shared value objects.

Each platform (Greenhouse, Lever, etc.) has its own module that implements
`Applicator`. The base contract enforces:
- `policy_allowed` is a hard gate. If False, the applicator refuses to run
  regardless of what the caller asks. LinkedIn uses this to permanently
  disallow automated submissions.
- `submit()` is the only mutation point. The registry picks the right
  applicator for a job's source.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel


class ApplicationPackage(BaseModel):
    job_id: str
    resume_pdf_key: str | None = None
    cover_letter_md: str | None = None
    suggested_answers: dict[str, str] = {}


class SubmissionResult(BaseModel):
    success: bool
    external_ref: str | None = None
    submitted_at: datetime | None = None
    message: str = ""
    raw: dict[str, Any] = {}


@runtime_checkable
class Applicator(Protocol):
    name: str
    policy_allowed: bool

    async def submit(self, application: Any, package: ApplicationPackage) -> SubmissionResult: ...
