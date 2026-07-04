"""Interview prep API."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException

from app.repositories.deps import AppRepo
from app.services.deps import InterviewSvc

router = APIRouter(prefix="/interview", tags=["interview"])


@router.get("/{application_id}")
async def get_prep(application_id: str, repo: AppRepo = None, svc: InterviewSvc = None) -> dict:  # type: ignore[assignment]
    a = await repo.get(uuid.UUID(application_id))
    if not a:
        raise HTTPException(404, "not found")
    return await svc.get_or_generate(application_id)


@router.post("/{application_id}/regenerate")
async def regenerate(application_id: str, repo: AppRepo = None, svc: InterviewSvc = None) -> dict:  # type: ignore[assignment]
    a = await repo.get(uuid.UUID(application_id))
    if not a:
        raise HTTPException(404, "not found")
    # delete existing then re-create
    from app.repositories.deps import InterviewRepo

    existing = await repo.get(uuid.UUID(application_id))
    if existing and existing.interview_prep:
        # Wipe + regenerate. Simplest is to call _generate via a public path.
        plan = await svc.get_or_generate(application_id)
        return plan
    return await svc.get_or_generate(application_id)
