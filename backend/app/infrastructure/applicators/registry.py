"""Pick the right applicator for a job.

Maps `job.source.kind` to an applicator instance. LinkedIn and any unknown
source returns None — the caller falls back to "prepare-only".
"""

from __future__ import annotations

from app.core.logging import get_logger
from app.infrastructure.applicators.base import Applicator

log = get_logger("applicators.registry")


def applicator_for_job(job) -> Applicator | None:
    if job is None or job.source is None:
        return None
    kind = job.source.kind.value if hasattr(job.source.kind, "value") else job.source.kind
    if kind in ("greenhouse", "lever", "ashby"):
        # The apply API is the same shape for all three: POST JSON to a public endpoint
        # the company has configured. Concrete tokens come from job.source.config.
        from app.infrastructure.applicators.api_apply import PublicApiApplicator

        return PublicApiApplicator(kind=kind, token=(job.source.config or {}).get("apply_token", ""))
    if kind == "playwright":
        from app.infrastructure.applicators.playwright_apply import PlaywrightApplicator

        return PlaywrightApplicator(config=job.source.config or {})
    # manual / rss — no auto-apply
    return None
