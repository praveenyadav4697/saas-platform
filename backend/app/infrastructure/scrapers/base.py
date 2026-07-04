"""JobSource protocol.

All scrapers implement this. `fetch()` returns a list of `RawJob`; the
normalizer is shared (services/discovery.py).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.domain.job import RawJob


@runtime_checkable
class JobSource(Protocol):
    name: str
    kind: str

    async def fetch(self, *, source_config: dict) -> list[RawJob]: ...
