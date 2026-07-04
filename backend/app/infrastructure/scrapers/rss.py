"""RSS feed scraper.

Generic: takes a list of feed URLs in `source_config["feeds"]` and yields
items whose title + description match the user's preferred keywords. No
auth, no rate-limit drama.
"""

from __future__ import annotations

import feedparser

from app.core.logging import get_logger
from app.domain.job import RawJob

log = get_logger("scrapers.rss")


class RssScraper:
    name = "rss"
    kind = "rss"

    async def fetch(self, *, source_config: dict) -> list[RawJob]:
        feeds: list[str] = source_config.get("feeds", []) or []
        keywords: list[str] = [k.lower() for k in (source_config.get("keywords") or [])]
        out: list[RawJob] = []
        for url in feeds:
            try:
                d = feedparser.parse(url)
            except Exception as exc:  # noqa: BLE001
                log.warning("feed parse failed", url=url, error=str(exc))
                continue
            for entry in d.entries:
                title = entry.get("title", "")
                link = entry.get("link", "")
                summary = entry.get("summary", "") or entry.get("description", "")
                if not title or not link:
                    continue
                blob = f"{title}\n{summary}".lower()
                if keywords and not any(k in blob for k in keywords):
                    continue
                out.append(
                    RawJob(
                        external_id=link,
                        company=(source_config.get("default_company") or d.feed.get("title", "RSS feed")),
                        title=title,
                        description=summary or title,
                        url=link,
                        remote_type="unknown",
                        raw={"feed": url, "published": entry.get("published", "")},
                    )
                )
        return out
