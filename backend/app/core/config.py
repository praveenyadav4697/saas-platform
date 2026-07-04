"""Application configuration loaded from environment variables / .env.

We use pydantic-settings so every value is typed and validated at startup.
Importing modules should pull `settings` from here, not instantiate their own.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- core ----
    app_env: Literal["development", "production", "test"] = "development"
    log_level: str = "INFO"
    storage_path: Path = Field(default=Path("./storage"))
    secret_key: str = "change-me"

    # ---- database ----
    database_url: str = (
        "postgresql+asyncpg://careeragent:careeragent@localhost:5432/careeragent"
    )
    database_url_sync: str = (
        "postgresql+psycopg2://careeragent:careeragent@localhost:5432/careeragent"
    )

    # ---- redis ----
    redis_url: str = "redis://localhost:6379/0"

    # ---- ollama ----
    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "llama3.1:8b-instruct"
    ollama_embed_model: str = "nomic-embed-text"
    ollama_request_timeout: float = 300.0

    # ---- scrapers ----
    scraper_playwright_enabled: bool = False
    scraper_user_agent: str = "PersonalCareerAgent/0.1 (+contact: you@example.com)"
    scraper_min_interval_seconds: float = 5.0
    scraper_respect_robots_txt: bool = True

    # ---- auto-apply ----
    auto_apply_enabled: bool = False
    auto_apply_confirm_phrase: str = "I_AUTHORIZE_AUTO_APPLY"

    # ---- smtp ----
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "careeragent@example.com"
    smtp_to: str = ""

    # ---- derived ----
    @field_validator("storage_path", mode="before")
    @classmethod
    def _expand_path(cls, v: str | Path) -> Path:
        return Path(v).expanduser().resolve()

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def auto_apply_authorized(self) -> bool:
        """Auto-apply is only on when *both* flags are set. UI should check this."""
        return self.auto_apply_enabled and bool(self.auto_apply_confirm_phrase)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


# Convenience: a module-level singleton. Use `get_settings()` in tests to override.
settings = get_settings()
