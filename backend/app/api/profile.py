"""Profile + preferences API."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas import PreferencesIn
from app.services.deps import ProfileSvc

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("")
async def get_profile(svc: ProfileSvc) -> dict:
    return await svc.get_state()


@router.patch("/preferences")
async def update_preferences(payload: PreferencesIn, svc: ProfileSvc) -> dict:
    return await svc.update_preferences(payload.model_dump(mode="json"))
