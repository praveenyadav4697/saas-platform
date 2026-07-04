"""Dashboard API."""

from __future__ import annotations

from fastapi import APIRouter

from app.services.deps import DashboardSvc

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
async def summary(svc: DashboardSvc) -> dict:  # type: ignore[assignment]
    return await svc.summary()
