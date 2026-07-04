"""FastAPI app factory.

The factory pattern (instead of a module-level app) makes it trivial to
spin up alternative app instances in tests with overridden dependencies.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

import httpx
from asgi_correlation_id import CorrelationIdMiddleware
from fastapi import FastAPI
from sqlalchemy import text

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.core.security import assert_localhost_or_warn
from app.db.session import async_session_factory


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    log = get_logger("app.startup")
    log.info("starting", env=settings.app_env, message=assert_localhost_or_warn())

    # Quick dependency probe — non-fatal: we just want startup noise.
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            r = await client.get(f"{settings.ollama_base_url}/api/tags")
            r.raise_for_status()
            log.info("ollama reachable", url=settings.ollama_base_url)
    except Exception as exc:  # noqa: BLE001 — startup logging only
        log.warning("ollama unreachable at startup", error=str(exc))

    try:
        async with async_session_factory() as s:
            await s.execute(text("SELECT 1"))
        log.info("postgres reachable")
    except Exception as exc:  # noqa: BLE001
        log.warning("postgres unreachable at startup", error=str(exc))

    yield
    log.info("shutting down")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Personal AI Career Agent",
        version="0.1.0",
        description="Local AI career assistant: resume parsing, job discovery, matching, tailoring, tracking, interview prep.",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # Bind to 127.0.0.1 — see Dockerfile / compose. CORS allows the local frontend only.
    from fastapi.middleware.cors import CORSMiddleware

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(CorrelationIdMiddleware)

    @app.get("/health", tags=["meta"])
    async def health() -> dict:
        """Liveness + dependency probe. Always 200 unless the process is dead."""
        components: dict[str, str] = {"app": "ok"}

        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                r = await client.get(f"{settings.ollama_base_url}/api/tags")
                components["ollama"] = "ok" if r.status_code == 200 else "degraded"
        except Exception:  # noqa: BLE001
            components["ollama"] = "down"

        try:
            async with async_session_factory() as s:
                await s.execute(text("SELECT 1"))
            components["postgres"] = "ok"
        except Exception:  # noqa: BLE001
            components["postgres"] = "down"

        try:
            # Redis ping is sync-cheap; do it inline.
            import redis  # local import to avoid hard dep at import time

            client = redis.from_url(settings.redis_url)
            client.ping()
            components["redis"] = "ok"
        except Exception:  # noqa: BLE001
            components["redis"] = "down"

        return {
            "status": "ok" if all(v == "ok" for v in components.values()) else "degraded",
            "components": components,
            "bind": assert_localhost_or_warn(),
            "auto_apply_authorized": settings.auto_apply_authorized,
            "playwright_scraper_enabled": settings.scraper_playwright_enabled,
        }

    # Routers — every endpoint is namespaced under /api (health stays at /).
    from app.api import (
        applications as applications_router,
        dashboard as dashboard_router,
        files as files_router,
        interview as interview_router,
        jobs as jobs_router,
        profile as profile_router,
        resume as resume_router,
        settings as settings_router,
        sources as sources_router,
    )

    for r in (
        dashboard_router.router,
        jobs_router.router,
        resume_router.router,
        applications_router.router,
        interview_router.router,
        profile_router.router,
        sources_router.router,
        settings_router.router,
        files_router.router,
    ):
        app.include_router(r, prefix="/api")

    return app


app = create_app()
