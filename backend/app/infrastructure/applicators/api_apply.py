"""Public-ATS applicator (Greenhouse / Lever / Ashby).

Submits via the public job board's "apply" endpoint using an API token the
user configured in the job source. Refuses to run without a token.

NOTE: This module is intentionally minimal — it POSTs a JSON payload to a
known endpoint. Each platform's exact payload shape differs; in practice the
host company has to have opted in to API-based applications. v1 keeps it
generic and surfaces errors in the submission result.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import httpx

from app.core.logging import get_logger
from app.infrastructure.applicators.base import Applicator, ApplicationPackage, SubmissionResult

log = get_logger("applicators.api")


# Per-platform endpoint templates. The {board} placeholder is the company's
# board token (e.g. greenhouse's slug or lever's site name).
ENDPOINTS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}/apply",
    "lever": "https://api.lever.co/v0/postings/{board}/{job_id}/apply",
    "ashby": "https://api.ashbyhq.com/posting-api/job/{job_id}/apply",
}


class PublicApiApplicator:
    name = "public_api"
    policy_allowed = True

    def __init__(self, kind: str, token: str) -> None:
        self.kind = kind
        self.token = token

    async def submit(self, application, package: ApplicationPackage) -> SubmissionResult:
        if not self.token:
            return SubmissionResult(
                success=False,
                message=f"{self.kind}: missing apply_token in job source config",
            )
        job = application.job
        board = (job.source.config or {}).get("board", "")
        url = ENDPOINTS.get(self.kind, "").format(board=board, job_id=job.external_id)
        if not url:
            return SubmissionResult(success=False, message=f"{self.kind}: no endpoint template")
        payload = {
            "job_id": job.external_id,
            "resume_pdf_key": package.resume_pdf_key,
            "cover_letter": package.cover_letter_md,
            "answers": package.suggested_answers,
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.post(url, json=payload, headers={"Authorization": f"Bearer {self.token}"})
            if r.status_code >= 400:
                return SubmissionResult(
                    success=False, message=f"HTTP {r.status_code}: {r.text[:500]}", raw=r.json() if r.headers.get("content-type", "").startswith("application/json") else {"text": r.text}
                )
            return SubmissionResult(
                success=True,
                external_ref=str(uuid.uuid4()),
                submitted_at=datetime.now(timezone.utc),
                message="submitted",
                raw=r.json() if r.headers.get("content-type", "").startswith("application/json") else {"text": r.text[:200]},
            )
        except httpx.HTTPError as exc:
            log.warning("applicator http error", error=str(exc))
            return SubmissionResult(success=False, message=str(exc))
