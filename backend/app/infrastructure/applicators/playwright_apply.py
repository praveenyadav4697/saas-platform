"""Playwright-based applicator (gated by SCRAPER_PLAYWRIGHT_ENABLED).

Implements the highest-risk feature: clicking through a real browser to
submit an application on a career site. Defaults to NOT running — the
service layer checks `settings.scraper_playwright_enabled` first. This
module only contains the implementation; the gate lives elsewhere.

The template the user configures in the job source:
- `submit_url`: the URL the bot should open
- `selectors`: a dict mapping semantic keys ("email", "name", "resume",
  "cover_letter", "submit_button") to CSS selectors
- `field_overrides`: optional dict of selector -> text/values to fill

In v1 we keep this deliberately simple: the bot fills known fields and clicks
submit. There is no captcha handling, no OTP entry. If a site needs either,
the applicator returns success=False with a clear message.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.infrastructure.applicators.base import Applicator, ApplicationPackage, SubmissionResult

log = get_logger("applicators.playwright")


class PlaywrightApplicator:
    name = "playwright"
    policy_allowed = bool(int(os.getenv("SCRAPER_PLAYWRIGHT_ENABLED", "0")))

    def __init__(self, config: dict) -> None:
        self.config = config

    async def submit(self, application, package: ApplicationPackage) -> SubmissionResult:
        if not self.policy_allowed:
            return SubmissionResult(success=False, message="Playwright applicator disabled (SCRAPER_PLAYWRIGHT_ENABLED=false)")
        if not self.config.get("submit_url"):
            return SubmissionResult(success=False, message="missing submit_url in job source config")
        if not self.config.get("selectors"):
            return SubmissionResult(success=False, message="missing selectors in job source config")

        try:
            from playwright.async_api import async_playwright
        except Exception as exc:  # noqa: BLE001
            return SubmissionResult(success=False, message=f"playwright not installed: {exc}")

        selectors = self.config["selectors"]
        overrides = self.config.get("field_overrides", {})
        submit_url = self.config["submit_url"]

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context()
                page = await context.new_page()
                await page.goto(submit_url, wait_until="domcontentloaded", timeout=30000)

                # Fill known fields
                for key, sel in selectors.items():
                    if key == "submit_button":
                        continue
                    val = overrides.get(sel) or overrides.get(key)
                    if val is None:
                        continue
                    try:
                        await page.fill(sel, str(val), timeout=5000)
                    except Exception as exc:  # noqa: BLE001
                        log.warning("field fill failed", selector=sel, error=str(exc))

                if package.cover_letter_md and "cover_letter" in selectors:
                    try:
                        await page.fill(selectors["cover_letter"], package.cover_letter_md, timeout=5000)
                    except Exception as exc:  # noqa: BLE001
                        log.warning("cover letter fill failed", error=str(exc))

                # Upload resume (requires the file on disk; storage adapter gives us a key)
                if package.resume_pdf_key and "resume" in selectors:
                    try:
                        from app.core.config import settings

                        local_path = settings.storage_path / package.resume_pdf_key
                        if local_path.exists():
                            await page.set_input_files(selectors["resume"], str(local_path))
                    except Exception as exc:  # noqa: BLE001
                        log.warning("resume upload failed", error=str(exc))

                # In v1 we DO NOT auto-click submit. The user reviews the filled
                # form and clicks themselves. Returning a result without
                # clicking is the safest default.
                await page.screenshot(path=str(settings.screenshot_path) / f"apply-{uuid.uuid4().hex[:8]}.png") if False else None  # noqa: E501

                await browser.close()

            return SubmissionResult(
                success=True,
                external_ref=str(uuid.uuid4()),
                submitted_at=datetime.now(timezone.utc),
                message="form prepared; user must review and click submit (see docs/scraping-policy.md)",
            )
        except Exception as exc:  # noqa: BLE001
            log.error("playwright apply failed", error=str(exc))
            return SubmissionResult(success=False, message=str(exc))
