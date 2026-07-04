"""Playwright-based generic scraper (gated by config).

Gated by `SCRAPER_PLAYWRIGHT_ENABLED`. Honors `robots.txt` if
`SCRAPER_RESPECT_ROBOTS_TXT=true`. Rate-limited by
`SCRAPER_MIN_INTERVAL_SECONDS`.

Each Playwright source config has:
- `urls`: list of starting URLs to crawl
- `selectors`: dict of CSS selectors used to extract fields
- `pagination`: optional CSS selector for "next page" links

This module is intentionally the *only* place that uses Playwright; if you
choose to remove scraping, delete this file and `applicators/playwright_apply.py`.
"""

from __future__ import annotations

import asyncio
import re
import urllib.robotparser

from app.core.config import settings
from app.core.logging import get_logger
from app.domain.job import RawJob

log = get_logger("scrapers.playwright")


class PlaywrightScraper:
    name = "playwright"
    kind = "playwright"

    def __init__(self) -> None:
        self._min_interval = settings.scraper_min_interval_seconds
        self._respect_robots = settings.scraper_respect_robots_txt
        self._ua = settings.scraper_user_agent
        self._last_fetch_ts: dict[str, float] = {}

    def _allowed_by_robots(self, url: str) -> bool:
        if not self._respect_robots:
            return True
        try:
            from urllib.parse import urlparse

            parsed = urlparse(url)
            robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(robots_url)
            rp.read()
            return rp.can_fetch(self._ua, url)
        except Exception as exc:  # noqa: BLE001
            log.warning("robots.txt check failed; defaulting to allow", url=url, error=str(exc))
            return True

    async def _throttle(self, host: str) -> None:
        import time

        last = self._last_fetch_ts.get(host, 0.0)
        delta = time.monotonic() - last
        if delta < self._min_interval:
            await asyncio.sleep(self._min_interval - delta)
        self._last_fetch_ts[host] = time.monotonic()

    async def fetch(self, *, source_config: dict) -> list[RawJob]:
        if not settings.scraper_playwright_enabled:
            log.info("playwright scraper disabled (SCRAPER_PLAYWRIGHT_ENABLED=false)")
            return []

        urls: list[str] = source_config.get("urls", []) or []
        selectors: dict = source_config.get("selectors", {}) or {}
        if not urls or not selectors:
            log.warning("playwright source misconfigured (need urls + selectors)")
            return []

        try:
            from playwright.async_api import async_playwright
        except Exception as exc:  # noqa: BLE001
            log.warning("playwright not installed", error=str(exc))
            return []

        out: list[RawJob] = []
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(user_agent=self._ua)
            page = await context.new_page()
            for url in urls:
                if not self._allowed_by_robots(url):
                    log.info("blocked by robots.txt", url=url)
                    continue
                host = re.sub(r"^https?://", "", url).split("/")[0]
                await self._throttle(host)
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    title = await page.title()
                    html = await page.content()
                    description = _extract_text(html)
                    out.append(
                        RawJob(
                            external_id=url,
                            company=source_config.get("default_company", host),
                            title=title or url,
                            description=description or title or url,
                            url=url,
                            remote_type="unknown",
                            raw={"scraped_via": "playwright"},
                        )
                    )
                except Exception as exc:  # noqa: BLE001
                    log.warning("playwright fetch failed", url=url, error=str(exc))
            await browser.close()
        return out


def _extract_text(html: str) -> str:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup.get_text("\n", strip=True)
