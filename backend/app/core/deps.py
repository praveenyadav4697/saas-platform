"""FastAPI dependency providers.

Wires services and infrastructure adapters into request handlers. Anything
declared here can be overridden in tests via app.dependency_overrides.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.llm.ollama import OllamaProvider
from app.infrastructure.notifier.base import Notifier
from app.infrastructure.notifier.composite import CompositeNotifier
from app.infrastructure.notifier.desktop import DesktopNotifier
from app.infrastructure.notifier.email_smtp import EmailNotifier
from app.infrastructure.storage.base import Storage
from app.infrastructure.storage.local import LocalStorage
from app.core.config import settings


async def get_db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session


# ---- infrastructure singletons (cheap to construct; cached at import) ----
_storage: Storage | None = None
_llm: LLMProvider | None = None
_notifier: Notifier | None = None


def get_storage() -> Storage:
    global _storage
    if _storage is None:
        _storage = LocalStorage(settings.storage_path)
    return _storage


def get_llm() -> LLMProvider:
    global _llm
    if _llm is None:
        _llm = OllamaProvider(
            base_url=settings.ollama_base_url,
            chat_model=settings.ollama_chat_model,
            embed_model=settings.ollama_embed_model,
            timeout=settings.ollama_request_timeout,
        )
    return _llm


def get_notifier() -> Notifier:
    global _notifier
    if _notifier is None:
        channels: list[Notifier] = [DesktopNotifier()]
        if settings.smtp_enabled and settings.smtp_host:
            channels.append(
                EmailNotifier(
                    host=settings.smtp_host,
                    port=settings.smtp_port,
                    username=settings.smtp_username,
                    password=settings.smtp_password,
                    sender=settings.smtp_from,
                    recipient=settings.smtp_to,
                )
            )
        _notifier = CompositeNotifier(channels)
    return _notifier


# ---- typed aliases for routes ----
DbSession = Annotated[AsyncSession, Depends(get_db)]
StorageDep = Annotated[Storage, Depends(get_storage)]
LLMDep = Annotated[LLMProvider, Depends(get_llm)]
NotifierDep = Annotated[Notifier, Depends(get_notifier)]
