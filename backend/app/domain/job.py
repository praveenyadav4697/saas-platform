"""Job domain model."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

RemoteType = Literal["unknown", "remote", "hybrid", "onsite"]


class RawJob(BaseModel):
    """A job before normalization. Produced by a scraper, consumed by the normalizer."""

    external_id: str
    company: str
    title: str
    description: str
    url: str
    location: str | None = None
    remote_type: RemoteType = "unknown"
    salary_min: int | None = None
    salary_max: int | None = None
    raw: dict = Field(default_factory=dict)
    posted_at: datetime | None = None
