"""Files API: streams artifacts from local storage to the browser."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core.config import settings
from app.infrastructure.storage.base import Storage
from app.core.deps import StorageDep

router = APIRouter(prefix="/files", tags=["files"])


@router.get("/{key:path}")
async def get_file(key: str, storage: Storage = None) -> FileResponse:  # type: ignore[assignment]
    if ".." in key.split("/") or key.startswith("/"):
        raise HTTPException(400, "invalid key")
    path = settings.storage_path / key
    if not path.exists():
        raise HTTPException(404, "not found")
    media = "application/pdf" if key.endswith(".pdf") else "application/octet-stream"
    return FileResponse(path, media_type=media, filename=path.name)
