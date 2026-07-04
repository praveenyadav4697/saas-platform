"""Composite notifier — fans out a single Notification to multiple channels."""

from __future__ import annotations

from app.core.logging import get_logger
from app.infrastructure.notifier.base import Notification, Notifier

log = get_logger("notifier.composite")


class CompositeNotifier:
    name = "composite"

    def __init__(self, channels: list[Notifier]) -> None:
        self.channels = channels

    async def send(self, n: Notification) -> bool:
        any_ok = False
        for ch in self.channels:
            try:
                ok = await ch.send(n)
                any_ok = any_ok or ok
            except Exception as exc:  # noqa: BLE001
                log.warning("notifier channel failed", channel=ch.name, error=str(exc))
        return any_ok
