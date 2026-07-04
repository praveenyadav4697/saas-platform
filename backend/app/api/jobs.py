"""Jobs API.

Mounted at /api. Manual ingest goes to a "manual" job source that is
auto-created on first use. After ingest, we run the matcher inline so the
job shows up with a score immediately.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.infrastructure.scrapers.manual import ingest_from_url_or_text
from app.repositories.deps import JobRepo, MatchRepo, SourceRepo
from app.schemas import JobIngestIn
from app.services.deps import CoverLetterSvc, DiscoverySvc, MatchingSvc, TailoringSvc

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("")
async def list_jobs(
    min_overall: float | None = None,
    priority: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
    repo: JobRepo = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    rows = await repo.list(min_overall=min_overall, priority=priority, limit=limit, offset=offset)
    total = await repo.count(min_overall=min_overall, priority=priority)
    out = []
    for j in rows:
        match = getattr(j, "match", None)
        out.append(
            {
                "id": str(j.id),
                "company": j.company,
                "title": j.title,
                "location": j.location,
                "remote_type": j.remote_type.value if hasattr(j.remote_type, "value") else j.remote_type,
                "url": j.url,
                "salary_min": j.salary_min,
                "salary_max": j.salary_max,
                "description": j.description[:500],
                "first_seen_at": j.first_seen_at.isoformat() if j.first_seen_at else None,
                "match_overall": match.overall if match else None,
                "match_priority": match.priority if match else None,
            }
        )
    return {"items": out, "total": total, "limit": limit, "offset": offset}


@router.post("/ingest")
async def ingest(
    payload: JobIngestIn,
    job_repo: JobRepo = None,  # type: ignore[assignment]
    source_repo: SourceRepo = None,  # type: ignore[assignment]
    matcher: MatchingSvc = None,  # type: ignore[assignment]
) -> dict:
    raw = await ingest_from_url_or_text(
        url=payload.url,
        description=payload.description,
        company=payload.company,
        title=payload.title,
        location=payload.location,
    )
    # Find or create the manual source
    sources = await source_repo.list(enabled_only=True)
    manual_src = next((x for x in sources if (x.kind.value if hasattr(x.kind, "value") else x.kind) == "manual"), None)
    if not manual_src:
        manual_src = await source_repo.create(
            kind="manual", name="Manual ingest", config={"description": "user-pasted jobs"}, enabled=True
        )
    job = await job_repo.upsert(manual_src.id, raw)
    # Run matching inline so the user sees the score immediately
    result = await matcher.match_job(str(job.id))
    return {
        "id": str(job.id),
        "company": job.company,
        "title": job.title,
        "match": result.model_dump(mode="json") if result else None,
    }


@router.get("/{job_id}")
async def get_job(job_id: str, job_repo: JobRepo = None, match_repo: MatchRepo = None) -> dict:  # type: ignore[assignment]
    job = await job_repo.get(uuid.UUID(job_id))
    if not job:
        raise HTTPException(404, "job not found")
    match = await match_repo.get_for_job(job.id)
    return {
        "id": str(job.id),
        "company": job.company,
        "title": job.title,
        "location": job.location,
        "remote_type": job.remote_type.value if hasattr(job.remote_type, "value") else job.remote_type,
        "url": job.url,
        "description": job.description,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "first_seen_at": job.first_seen_at.isoformat() if job.first_seen_at else None,
        "match": {
            "overall": match.overall,
            "priority": match.priority,
            "sub_scores": {
                "skill": match.skill, "experience": match.experience, "technology": match.technology,
                "education": match.education, "domain": match.domain, "seniority": match.seniority,
                "salary": match.salary, "location": match.location, "ats": match.ats,
            },
            "interview_probability": match.interview_probability,
            "explanation": match.explanation,
        } if match else None,
    }


@router.post("/{job_id}/rematch")
async def rematch(job_id: str, matcher: MatchingSvc) -> dict:  # type: ignore[assignment]
    r = await matcher.match_job(job_id)
    return r.model_dump(mode="json") if r else {"error": "no profile"}


@router.post("/{job_id}/tailor")
async def tailor(job_id: str, svc: TailoringSvc) -> dict:  # type: ignore[assignment]
    return await svc.tailor(job_id)


@router.post("/{job_id}/cover-letter")
async def cover_letter(job_id: str, style: str = "formal", svc: CoverLetterSvc = None) -> dict:  # type: ignore[assignment]
    return await svc.generate(job_id, style=style)  # type: ignore[arg-type]
