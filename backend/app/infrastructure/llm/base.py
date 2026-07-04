"""LLM provider protocol.

All LLM access goes through this interface so a future swap (e.g. OpenAI) is a
one-file change. The protocol declares three operations the rest of the app
actually uses: chat (text generation), structured (JSON), and embed (vectors).
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class LLMProvider(Protocol):
    """Thin interface over any chat + embedding model."""

    name: str

    async def chat(self, prompt: str, *, system: str | None = None, temperature: float = 0.2) -> str: ...

    async def structured(
        self,
        prompt: str,
        schema: dict[str, Any],
        *,
        system: str | None = None,
    ) -> dict[str, Any]:
        """Ask the model for JSON matching `schema`. Raises on parse failure."""
        ...

    async def embed(self, text: str) -> list[float]:
        """Return a single embedding vector for `text`."""
        ...

    async def embed_batch(self, texts: list[str]) -> list[list[float]]: ...

    async def health(self) -> bool: ...
