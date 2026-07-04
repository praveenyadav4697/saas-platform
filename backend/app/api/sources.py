"""Job source API: list/create/update/delete sources, poll now."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException

from app.repositories.deps import SourceRepo
from app.schemas import SourceIn
from app.services.deps import DiscoverySvc

router = APIRouter(prefix="/sources", tags=["sources"])


@router.get("")
async def list_sources(enabled_only: bool = False, repo: SourceRepo = None) -> list[dict]:  # type: ignore[assignment]
    sources = await repo.list(enabled_only=enabled_only)
    return [
        {
            "id": str(s.id),
            "kind": s.kind.value if hasattr(s.kind, "value") else s.kind,
            "name": s.name,
            "enabled": s.enabled,
            "config": s.config,
            "last_polled_at": s.last_polled_at.isoformat() if s.last_polled_at else None,
            "last_error": s.last_error,
        }
        for s in sources
    ]


@router.post("")
async def create_source(payload: SourceIn, repo: SourceRepo = None) -> dict:  # type: ignore[assignment]
    s = await repo.create(kind=payload.kind, name=payload.name, config=payload.config, enabled=payload.enabled)
    return {"id": str(s.id), "kind": s.kind.value, "name": s.name, "enabled": s.enabled, "config": s.config}


@router.patch("/{source_id}")
async def update_source(source_id: str, payload: SourceIn, repo: SourceRepo = None) -> dict:  # type: ignore[assignment]
    s = await repo.update(
        uuid.UUID(source_id),
        kind=payload.kind,
        name=payload.name,
        enabled=payload.enabled,
        config=payload.config,
    )
    return {"id": str(s.id), "kind": s.kind.value, "name": s.name, "enabled": s.enabled, "config": s.config}


@router.delete("/{source_id}")
async def delete_source(source_id: str, repo: SourceRepo = None) -> dict:  # type: ignore[assignment]
    await repo.delete(uuid.UUID(source_id))
    return {"ok": True}


@router.post("/{source_id}/poll")
async def poll_source(source_id: str, svc: DiscoverySvc) -> dict:  # type: ignore[assignment]
    try:
        return await svc.poll_source(source_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, str(exc)) from None
