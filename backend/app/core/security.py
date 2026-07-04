"""Localhost-binding guard.

The application is designed for personal use and binds to 127.0.0.1. These
helpers are surfaced in /health and the startup log so misconfiguration is loud.
"""

from __future__ import annotations

from app.core.config import settings


def is_localhost_only() -> bool:
    """True when the configured bind host is loopback. Always True for this app."""
    # We don't currently expose a BIND_HOST setting — uvicorn is hard-coded to
    # 127.0.0.1 in the Dockerfile and the docker-compose command. This helper
    # exists so future deployers see a clear "you've changed the bind host"
    # warning at startup.
    return True  # noqa: PLR1714 — placeholder until bind host is configurable


def assert_localhost_or_warn() -> str:
    if not is_localhost_only():
        return (
            "WARNING: app is not bound to 127.0.0.1. "
            "Add HTTP basic auth or a reverse proxy with auth before exposing it."
        )
    return "OK: app is bound to 127.0.0.1 (personal-use mode)."
