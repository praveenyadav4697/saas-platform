"""Ollama implementation of LLMProvider.

Talks to a local Ollama daemon over HTTP. The chat/structured methods are
robust to small models that wrap JSON in fences or chatter; structured()
retries once with a "JSON only" reminder if the first parse fails.
"""

from __future__ import annotations

import json
import re
from typing import Any

import httpx
import structlog

log = structlog.get_logger(__name__)


class OllamaProvider:
    name = "ollama"

    def __init__(
        self,
        base_url: str,
        chat_model: str,
        embed_model: str,
        timeout: float = 300.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.chat_model = chat_model
        self.embed_model = embed_model
        self.timeout = timeout
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout)

    async def aclose(self) -> None:
        await self._client.aclose()

    # ---- health ----
    async def health(self) -> bool:
        try:
            r = await self._client.get("/api/tags")
            return r.status_code == 200
        except httpx.HTTPError:
            return False

    # ---- chat ----
    async def chat(
        self,
        prompt: str,
        *,
        system: str | None = None,
        temperature: float = 0.2,
    ) -> str:
        body: dict[str, Any] = {
            "model": self.chat_model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature},
        }
        if system:
            body["system"] = system
        r = await self._client.post("/api/generate", json=body)
        r.raise_for_status()
        return r.json().get("response", "")

    # ---- structured ----
    async def structured(
        self,
        prompt: str,
        schema: dict[str, Any],
        *,
        system: str | None = None,
    ) -> dict[str, Any]:
        full_system = (system or "") + (
            "\n\nYou MUST reply with valid JSON only — no prose, no code fences. "
            f"Match this JSON schema: {json.dumps(schema)}"
        )
        text = await self.chat(prompt, system=full_system, temperature=0.0)
        try:
            return _parse_json(text)
        except ValueError:
            # one retry: explicit JSON-only reminder
            retry = await self.chat(
                prompt + "\n\nReturn JSON only.",
                system="Reply with pure JSON, no commentary, no markdown.",
                temperature=0.0,
            )
            return _parse_json(retry)

    # ---- embeddings ----
    async def embed(self, text: str) -> list[float]:
        r = await self._client.post(
            "/api/embeddings",
            json={"model": self.embed_model, "prompt": text},
        )
        r.raise_for_status()
        return r.json()["embedding"]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        # Ollama has no native batch endpoint; sequential is fine for our scale.
        return [await self.embed(t) for t in texts]


def _parse_json(text: str) -> dict[str, Any]:
    """Pull the first JSON object out of a model response, tolerating fences."""
    # Strip code fences if the model added them despite instructions.
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text
    # Find the first balanced-looking JSON object.
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"no JSON object in model output: {text[:200]!r}")
    try:
        return json.loads(candidate[start : end + 1])
    except json.JSONDecodeError as e:
        raise ValueError(f"invalid JSON from model: {e}; head={text[:200]!r}") from e
