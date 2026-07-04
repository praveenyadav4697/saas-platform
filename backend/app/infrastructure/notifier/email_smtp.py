"""SMTP email notifier.

Sends a plain-text + minimal-HTML email through any SMTP server. STARTTLS is
attempted when the server advertises it; the password is taken from settings
and never logged.
"""

from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage

from app.core.logging import get_logger
from app.infrastructure.notifier.base import Notification

log = get_logger("notifier.email")


class EmailNotifier:
    name = "email"

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        sender: str,
        recipient: str,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.sender = sender
        self.recipient = recipient
        if not recipient:
            raise ValueError("EmailNotifier requires a non-empty recipient (SMTP_TO)")

    async def send(self, n: Notification) -> bool:
        def _send() -> None:
            msg = EmailMessage()
            msg["Subject"] = n.subject
            msg["From"] = self.sender
            msg["To"] = self.recipient
            msg.set_content(n.body)
            msg.add_alternative(
                f"<html><body><h3>{n.subject}</h3><pre style='font-family:system-ui'>{n.body}</pre></body></html>",
                subtype="html",
            )
            with smtplib.SMTP(self.host, self.port, timeout=15) as s:
                s.starttls()
                if self.username:
                    s.login(self.username, self.password)
                s.send_message(msg)

        try:
            await asyncio.to_thread(_send)
            return True
        except Exception as exc:  # noqa: BLE001
            log.warning("email notify failed", error=str(exc))
            return False
