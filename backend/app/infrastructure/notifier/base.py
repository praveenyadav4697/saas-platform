"""Notifier interface and a simple notification record.

Notifications are *both* persisted to the `notification` table and dispatched
through zero or more channels (desktop, email). The DB row is the source of
truth for "did we try to notify the user?" so the dashboard can show it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class Notification:
    kind: str  # e.g. "high_match_job", "application_status", "interview_scheduled"
    subject: str
    body: str
    metadata: dict | None = None


@runtime_checkable
class Notifier(Protocol):
    name: str

    async def send(self, n: Notification) -> bool: ...
