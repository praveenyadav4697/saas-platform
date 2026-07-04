"""Lever public postings API.

Docs: https://hire.lever.co/developer/documentation
The public endpoint requires no auth and returns all open postings for a site.
"""

from __future__ import annotations

import httpx

from app.core.logging import get_logger
from app.domain.job import RawJob

log = get_logger("scrapers.lever")

API = "https://api.lever.co/v0/postings/{site}?mode=json"


class LeverScraper:
    name = "lever"
    kind = "lever"

    async def fetch(self, *, source_config: dict) -> list[RawJob]:
        site = source_config.get("site")
        if not site:
            log.warning("lever source missing `site`")
            return []
        url = API.format(site=site)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.get(url, headers={"User-Agent": "PersonalCareerAgent/0.1"})
                r.raise_for_status()
                data = r.json()
        except httpx.HTTPError as exc:
            log.warning("lever fetch failed", site=site, error=str(exc))
            return []

        out: list[RawJob] = []
        for j in data:
            description = "\n\n".join(
                (j.get("description") or "") + "\n" + (j.get("lists") or [{}])[0].get("text", "")
            ) or j.get("descriptionPlain", "")
            cats = j.get("categories", {}) or {}
            location = cats.get("location", "")
            commitment = cats.get("commitment", "")
            out.append(
                RawJob(
                    external_id=str(j.get("id")),
                    company=site,
                    title=j.get("text", ""),
                    description=description,
                    url=j.get("hostedUrl", ""),
                    location=location or commitment,
                    remote_type="unknown",
                    raw=j,
                )
            )
        return out
