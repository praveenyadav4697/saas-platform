"""Resume API: upload, list versions, download."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response

from app.core.config import settings
from app.repositories.deps import ResumeRepo
from app.services.deps import ProfileSvc

router = APIRouter(prefix="/resume", tags=["resume"])


@router.post("/upload")
async def upload_resume(file: UploadFile = File(...), svc: ProfileSvc = None) -> dict[str, Any]:  # type: ignore[assignment]
    data = await file.read()
    if not data:
        raise HTTPException(400, "empty file")
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(400, "file too large (>10MB)")
    try:
        return await svc.upload_resume(data=data, filename=file.filename or "resume")
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.get("/versions")
async def list_versions(job_id: str | None = None, repo: ResumeRepo = None) -> list[dict]:  # type: ignore[assignment]
    versions = await repo.list_versions(job_id=uuid.UUID(job_id) if job_id else None)
    return [
        {
            "id": str(v.id),
            "label": v.label,
            "job_id": str(v.job_id) if v.job_id else None,
            "pdf_url": f"/api/files/{v.pdf_key}" if v.pdf_key else None,
            "docx_url": f"/api/files/{v.docx_key}" if v.docx_key else None,
            "ats_score": v.ats_score,
            "diff_summary": v.diff_summary,
            "created_at": v.created_at.isoformat() if v.created_at else None,
        }
        for v in versions
    ]


@router.get("/versions/{version_id}/download")
async def download_version(version_id: str, fmt: str = "pdf", repo: ResumeRepo = None) -> Response:  # type: ignore[assignment]
    v = await repo.get(uuid.UUID(version_id))
    if not v:
        raise HTTPException(404, "version not found")
    key = v.pdf_key if fmt == "pdf" else v.docx_key
    if not key:
        raise HTTPException(404, "format not available")
    path = settings.storage_path / key
    if not path.exists():
        raise HTTPException(404, "file missing on disk")
    media = "application/pdf" if fmt == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return FileResponse(path, media_type=media, filename=path.name)
