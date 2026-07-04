"""Desktop (toast) notifications via plyer.

plyer is best-effort across platforms. On Linux without a notification daemon
it will silently no-op; on Windows it uses Windows toast, on macOS it uses
NSUserNotification. Failure to deliver is logged but never raised.
"""

from __future__ import annotations

import asyncio

from app.core.logging import get_logger
from app.infrastructure.notifier.base import Notification

log = get_logger("notifier.desktop")


class DesktopNotifier:
    name = "desktop"

    async def send(self, n: Notification) -> bool:
        try:
            from plyer import notification as _plyer  # local import; not all envs have it
        except Exception as exc:  # noqa: BLE001
            log.debug("plyer unavailable, skipping desktop notify", error=str(exc))
            return False

        try:
            await asyncio.to_thread(
                _plyer.notify,
                title=n.subject,
                message=n.body[:256],  # OS toasts truncate anyway
                app_name="Career Agent",
            )
            return True
        except Exception as exc:  # noqa: BLE001
            log.warning("desktop notify failed", error=str(exc))
            return False
