"""Manual URL/paste ingestion.

Accepts either a URL (we fetch and extract main text) or a raw description
the user pasted. If the URL is from a known ATS host, we try the public API
first before falling back to HTML extraction.
"""

from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup

from app.core.logging import get_logger
from app.domain.job import RawJob

log = get_logger("scrapers.manual")

ATS_HOST_RE = re.compile(r"(greenhouse\.io|lever\.co|ashbyhq\.com|boards\.greenhouse\.io)", re.I)


class ManualScraper:
    name = "manual"
    kind = "manual"

    async def fetch(self, *, source_config: dict) -> list[RawJob]:
        # Manual ingest uses a per-call API endpoint, not a poller. This method
        # is here for protocol compatibility and is never called from beat.
        return []


async def ingest_from_url_or_text(
    *,
    url: str | None,
    description: str | None,
    company: str | None = None,
    title: str | None = None,
    location: str | None = None,
) -> RawJob:
    """The actual entry point used by the manual API endpoint."""
    if not url and not description:
        raise ValueError("must provide either `url` or `description`")

    if url and not description:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            r = await client.get(url, headers={"User-Agent": "PersonalCareerAgent/0.1"})
            r.raise_for_status()
            html = r.text
        text, parsed_company, parsed_title = _extract_main_text(html, url)
        return RawJob(
            external_id=url,
            company=company or parsed_company or "Unknown",
            title=title or parsed_title or "Unknown role",
            description=description or text,
            url=url,
            location=location,
            remote_type="unknown",
            raw={"source": "manual", "url": url},
        )

    # description-only
    if not url:
        url = "manual://local"
    return RawJob(
        external_id=url,
        company=company or "Unknown",
        title=title or "Unknown role",
        description=description or "",
        url=url,
        location=location,
        remote_type="unknown",
        raw={"source": "manual"},
    )


def _extract_main_text(html: str, url: str) -> tuple[str, str | None, str | None]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    company = None
    title = None
    if m := soup.find("meta", attrs={"property": "og:site_name"}):
        company = m.get("content")
    if m := soup.find("meta", attrs={"property": "og:title"}):
        title = m.get("content")
    text = soup.get_text("\n", strip=True)
    # light de-noise
    lines = [ln for ln in text.split("\n") if ln and len(ln) > 1]
    return "\n".join(lines), company, title
