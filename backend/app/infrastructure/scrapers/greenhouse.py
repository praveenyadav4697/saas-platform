"""Greenhouse public job-board API.

Docs: https://developers.greenhouse.io/job-board.html
We use the *public* `boards-api.greenhouse.io` endpoint; no token required.
"""

from __future__ import annotations

import httpx

from app.core.logging import get_logger
from app.domain.job import RawJob

log = get_logger("scrapers.greenhouse")

API = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs"


class GreenhouseScraper:
    name = "greenhouse"
    kind = "greenhouse"

    async def fetch(self, *, source_config: dict) -> list[RawJob]:
        board = source_config.get("board")
        if not board:
            log.warning("greenhouse source missing `board`")
            return []
        url = API.format(board=board)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.get(url, headers={"User-Agent": "PersonalCareerAgent/0.1"})
                r.raise_for_status()
                data = r.json()
        except httpx.HTTPError as exc:
            log.warning("greenhouse fetch failed", board=board, error=str(exc))
            return []

        out: list[RawJob] = []
        for j in data.get("jobs", []):
            content = j.get("content", "") or ""
            stripped = _strip_html(content)
            location = (j.get("location") or {}).get("name", "")
            out.append(
                RawJob(
                    external_id=str(j.get("id")),
                    company=board,
                    title=j.get("title", ""),
                    description=stripped,
                    url=j.get("absolute_url", ""),
                    location=location,
                    remote_type="unknown",
                    raw=j,
                )
            )
        return out


def _strip_html(html: str) -> str:
    import re

    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text).strip()
