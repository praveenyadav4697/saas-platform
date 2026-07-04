"""Settings API — exposes the feature flags the UI needs to render correctly."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def get_settings() -> dict:
    return {
        "playwright_scraper_enabled": settings.scraper_playwright_enabled,
        "auto_apply_enabled": settings.auto_apply_enabled,
        "auto_apply_authorized": settings.auto_apply_authorized,
        "scraper_user_agent": settings.scraper_user_agent,
        "scraper_min_interval_seconds": settings.scraper_min_interval_seconds,
        "ollama_chat_model": settings.ollama_chat_model,
        "ollama_embed_model": settings.ollama_embed_model,
        "app_env": settings.app_env,
    }
