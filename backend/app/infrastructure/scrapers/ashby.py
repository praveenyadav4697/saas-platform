"""Ashby public job posting API.

Docs: https://developers.ashbyhq.com/publicjobposting
Single endpoint per company; no auth; returns one job at a time via the
listing endpoint.
"""

from __future__ import annotations

import httpx

from app.core.logging import get_logger
from app.domain.job import RawJob

log = get_logger("scrapers.ashby")

LIST = "https://api.ashbyhq.com/posting-api/job-board/{board}"


class AshbyScraper:
    name = "ashby"
    kind = "ashby"

    async def fetch(self, *, source_config: dict) -> list[RawJob]:
        board = source_config.get("board")
        if not board:
            log.warning("ashby source missing `board`")
            return []
        url = LIST.format(board=board)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.get(url, headers={"User-Agent": "PersonalCareerAgent/0.1"})
                r.raise_for_status()
                data = r.json()
        except httpx.HTTPError as exc:
            log.warning("ashby fetch failed", board=board, error=str(exc))
            return []

        out: list[RawJob] = []
        for j in data.get("jobs", []):
            description = j.get("descriptionPlain") or j.get("descriptionHtml", "")
            location = j.get("location", "")
            remote = j.get("workplaceType", "Unknown")
            out.append(
                RawJob(
                    external_id=str(j.get("id")),
                    company=board,
                    title=j.get("title", ""),
                    description=description,
                    url=j.get("applyUrl", j.get("jobUrl", "")),
                    location=location,
                    remote_type=_remote(remote),
                    raw=j,
                )
            )
        return out


def _remote(s: str) -> str:
    s = (s or "").lower()
    if "remote" in s:
        return "remote"
    if "hybrid" in s:
        return "hybrid"
    if "office" in s or "onsite" in s:
        return "onsite"
    return "unknown"
