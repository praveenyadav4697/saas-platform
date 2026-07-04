"""Applications API."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException

from app.schemas import ApplicationPatch
from app.services.deps import ApplicatorSvc, TrackerSvc

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("")
async def list_apps(svc: TrackerSvc) -> list[dict]:  # type: ignore[assignment]
    return await svc.list_all()


@router.post("")
async def create_app(job_id: str, svc: TrackerSvc) -> dict:  # type: ignore[assignment]
    return await svc.create_for_job(job_id)


@router.get("/{app_id}")
async def get_app(app_id: str, svc: TrackerSvc) -> dict:  # type: ignore[assignment]
    try:
        return await svc.get(app_id)
    except KeyError:
        raise HTTPException(404, "not found") from None


@router.patch("/{app_id}")
async def patch_app(app_id: str, payload: ApplicationPatch, svc: TrackerSvc) -> dict:  # type: ignore[assignment]
    if payload.state:
        try:
            return await svc.transition(app_id, to_state=payload.state, note=payload.notes)
        except KeyError:
            raise HTTPException(404, "not found") from None
        except ValueError as e:
            raise HTTPException(400, str(e)) from None
    return await svc.update_meta(
        app_id,
        notes=payload.notes,
        external_ref=payload.external_ref,
        recruiter_contact=payload.recruiter_contact,
        follow_up_at=payload.follow_up_at,
    )


@router.get("/{app_id}/events")
async def list_events(app_id: str, svc: TrackerSvc) -> list[dict]:  # type: ignore[assignment]
    from app.repositories.deps import AppRepo

    a = await svc.apps.get(uuid.UUID(app_id))
    if not a:
        raise HTTPException(404, "not found")
    return [
        {
            "from_state": e.from_state.value if e.from_state else None,
            "to_state": e.to_state.value,
            "note": e.note,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in a.events
    ]


@router.post("/{app_id}/prepare")
async def prepare(app_id: str, svc: ApplicatorSvc) -> dict:  # type: ignore[assignment]
    a = await svc.apps.get(uuid.UUID(app_id))
    if not a:
        raise HTTPException(404, "not found")
    return await svc.build_package(str(a.job_id))


@router.post("/{app_id}/submit")
async def submit(app_id: str, svc: ApplicatorSvc) -> dict:  # type: ignore[assignment]
    try:
        return await svc.submit(app_id)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from None
    except KeyError:
        raise HTTPException(404, "not found") from None
    except RuntimeError as e:
        raise HTTPException(400, str(e)) from None
