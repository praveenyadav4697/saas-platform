"""Fakes used in tests.

The services depend on protocols; the fakes satisfy the protocols without
touching the database or the network. Use these to test business logic in
isolation.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from app.db import models as orm
from app.domain import repositories as proto
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.notifier.base import Notification, Notifier
from app.infrastructure.storage.base import Storage


class FakeLLM(LLMProvider):
    """Returns canned responses. Tests inject the next response."""

    def __init__(self) -> None:
        self.name = "fake"
        self.chat_responses: list[str] = []
        self.structured_responses: list[dict] = []
        self.embeddings: dict[str, list[float]] = {}

    async def chat(self, prompt: str, *, system: str | None = None, temperature: float = 0.2) -> str:
        if not self.chat_responses:
            return "{}"
        return self.chat_responses.pop(0)

    async def structured(self, prompt: str, schema: dict[str, Any], *, system: str | None = None) -> dict[str, Any]:
        if not self.structured_responses:
            return {}
        return self.structured_responses.pop(0)

    async def embed(self, text: str) -> list[float]:
        # Deterministic 4-dim vector based on length buckets — good enough for cosine comparisons in tests.
        h = abs(hash(text)) % 1000
        return [((h >> i) & 0xFF) / 255.0 for i in range(0, 32, 8)] + [0.1, 0.2]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [await self.embed(t) for t in texts]

    async def health(self) -> bool:
        return True


class FakeNotifier(Notifier):
    def __init__(self) -> None:
        self.name = "fake"
        self.sent: list[Notification] = []

    async def send(self, n: Notification) -> bool:
        self.sent.append(n)
        return True


class FakeStorage(Storage):
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def put_bytes(self, key: str, data: bytes, content_type: str | None = None) -> str:
        self.objects[key] = data
        return key

    async def get_bytes(self, key: str) -> bytes:
        return self.objects[key]

    async def exists(self, key: str) -> bool:
        return key in self.objects

    def public_path(self, key: str) -> str:
        return f"/api/files/{key}"


# ---- in-memory repositories ----
class InMemoryProfileRepo:
    def __init__(self) -> None:
        self.profile: orm.CandidateProfile | None = None
        self.prefs: orm.CareerPreferences | None = None

    async def get(self) -> orm.CandidateProfile | None:
        return self.profile

    async def upsert(self, *, full_name: str, email: str, summary: str | None = None) -> orm.CandidateProfile:
        if not self.profile:
            self.profile = orm.CandidateProfile(full_name=full_name, email=email, summary=summary)
            self.prefs = orm.CareerPreferences(profile_id=self.profile.id, data={})
        else:
            self.profile.full_name = full_name
            self.profile.email = email
            if summary is not None:
                self.profile.summary = summary
        return self.profile

    async def set_resume(self, *, raw_text: str, parsed: dict, inferred: dict) -> orm.CandidateProfile:
        if not self.profile:
            raise RuntimeError("no profile")
        self.profile.raw_resume_text = raw_text
        self.profile.parsed_json = parsed
        self.profile.inferred = inferred
        return self.profile


class InMemoryPrefsRepo:
    def __init__(self, profiles: InMemoryProfileRepo) -> None:
        self.profiles = profiles

    async def get(self) -> orm.CareerPreferences:
        if not self.profiles.profile or not self.profiles.prefs:
            raise RuntimeError("no profile")
        return self.profiles.prefs

    async def update(self, data: dict) -> orm.CareerPreferences:
        if not self.profiles.prefs:
            raise RuntimeError("no profile")
        self.profiles.prefs.data = {**(self.profiles.prefs.data or {}), **data}
        return self.profiles.prefs


class InMemoryJobRepo:
    def __init__(self) -> None:
        self.jobs: dict[uuid.UUID, orm.Job] = {}

    @staticmethod
    def _hash(raw) -> str:
        import hashlib

        canonical = f"{raw.company}|{raw.title}|{raw.location or ''}|{raw.description[:200]}"
        return hashlib.sha256(canonical.encode()).hexdigest()

    async def upsert(self, source_id: uuid.UUID, raw_job) -> orm.Job:
        for j in self.jobs.values():
            if j.source_id == source_id and j.external_id == raw_job.external_id:
                j.last_seen_at = datetime.utcnow()
                return j
        job = orm.Job(
            source_id=source_id,
            external_id=raw_job.external_id,
            company=raw_job.company,
            title=raw_job.title,
            location=raw_job.location,
            remote_type=orm.RemoteType(raw_job.remote_type or "unknown"),
            description=raw_job.description,
            url=raw_job.url,
            salary_min=raw_job.salary_min,
            salary_max=raw_job.salary_max,
            raw=raw_job.raw or {},
            hash=self._hash(raw_job),
        )
        self.jobs[job.id] = job
        return job

    async def get(self, job_id: uuid.UUID) -> orm.Job | None:
        return self.jobs.get(job_id)

    async def list(self, **kwargs) -> list[orm.Job]:
        return list(self.jobs.values())

    async def count(self, **kwargs) -> int:
        return len(self.jobs)

    async def recently_seen(self, since: datetime, *, limit: int = 100) -> list[orm.Job]:
        return [j for j in self.jobs.values() if j.first_seen_at and j.first_seen_at >= since][:limit]


class InMemoryMatchRepo:
    def __init__(self) -> None:
        self.matches: dict[uuid.UUID, orm.MatchScore] = {}

    async def get_for_job(self, job_id: uuid.UUID) -> orm.MatchScore | None:
        return self.matches.get(job_id)

    async def upsert(self, job_id: uuid.UUID, **fields) -> orm.MatchScore:
        m = self.matches.get(job_id)
        if m:
            for k, v in fields.items():
                setattr(m, k, v)
            return m
        m = orm.MatchScore(job_id=job_id, **fields)
        self.matches[job_id] = m
        return m
