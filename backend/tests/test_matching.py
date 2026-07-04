"""Tests for the matching engine's sub-scoring logic.

These tests don't touch the DB or the network — they exercise the pure-Python
helpers and the MatchingService against in-memory fakes. The integration
test in test_discovery_to_match.py runs the full ingest → match flow against
SQLite (in-memory).
"""

from __future__ import annotations

import uuid

import pytest

from app.domain.preferences import Preferences
from app.domain.job import RawJob
from app.services.matching import (
    _ats_score,
    _domain_score,
    _interview_probability,
    _location_score,
    _priority,
    _salary_score,
    _seniority_score,
    _skill_score,
    _weighted_overall,
    _technology_score,
    _experience_score,
    _education_score,
)
from tests.fakes import (
    FakeLLM,
    InMemoryJobRepo,
    InMemoryMatchRepo,
    InMemoryPrefsRepo,
    InMemoryProfileRepo,
)


# ---- pure helpers ----
def test_skill_score_counts_overlap():
    resume = {"skills": ["Python", "FastAPI", "Postgres"], "technical": []}
    jd = "We need a Python developer with FastAPI and PostgreSQL experience."
    s = _skill_score(resume, jd)
    assert s > 0.4


def test_skill_score_zero_when_no_skills():
    assert _skill_score({}, "anything") == 0.0


def test_technology_score_uses_technical_field():
    resume = {"technical": ["kubernetes", "terraform", "go"]}
    jd = "Strong kubernetes and terraform skills required; nice to have: go, helm."
    assert _technology_score(resume, jd) > 0.5


def test_seniority_score_aligns_mid_with_mid_jd():
    inf = {"seniority": "senior"}
    jd = "Looking for a senior engineer"
    assert _seniority_score(inf, jd) > 0.8


def test_seniority_penalises_mismatch():
    inf = {"seniority": "junior"}
    jd = "Looking for a principal engineer"
    assert _seniority_score(inf, jd) < 0.6


def test_salary_score_meets_minimum():
    prefs = Preferences(min_salary=120000)
    assert _salary_score(prefs, 130000, 160000) == 1.0


def test_salary_score_partial_when_only_max_meets():
    prefs = Preferences(min_salary=120000)
    # smin below, smax above
    assert 0.5 < _salary_score(prefs, 100000, 140000) < 0.9


def test_location_score_remote_match():
    prefs = Preferences(remote="remote")
    assert _location_score(prefs, "Anywhere", "remote") == 1.0


def test_ats_score_full_sections():
    resume = {
        "summary": "x",
        "experience": [{"company": "a"}],
        "skills": ["a", "b", "c"],
        "education": [{"institution": "u"}],
    }
    jd = " ".join(["alpha", "beta", "gamma"] * 10)
    assert _ats_score(resume, jd) > 0.2


def test_weighted_overall_normalizes():
    from app.domain.match import SubScores

    sub = SubScores(skill=0.5, experience=0.5, technology=0.5, education=0.5,
                    domain=0.5, seniority=0.5, salary=0.5, location=0.5, ats=0.5)
    assert abs(_weighted_overall(sub, Preferences().weights) - 0.5) < 1e-6


def test_interview_probability_monotonic():
    p_low = _interview_probability(0.2, 0.3, 0.3)
    p_high = _interview_probability(0.9, 0.9, 0.9)
    assert p_low < p_high


def test_priority_bucketing():
    assert _priority(0.9, 0.5) == "high"
    assert _priority(0.6, 0.5) == "medium"
    assert _priority(0.4, 0.5) == "low"


# ---- service-level ----
def test_match_service_writes_explanation():
    from app.services.matching import MatchingService
    from app.db import models as orm

    import asyncio

    profile_repo = InMemoryProfileRepo()
    prefs_repo = InMemoryPrefsRepo(profile_repo)
    job_repo = InMemoryJobRepo()
    match_repo = InMemoryMatchRepo()
    llm = FakeLLM()
    llm.structured_responses = [
        {
            "summary": "Strong match on Python/FastAPI; salary below preferred.",
            "highlights": ["Python", "FastAPI"],
            "concerns": ["salary"],
            "recommended_next_step": "Tailor resume; confirm salary expectations.",
        }
    ]

    profile = asyncio.run(profile_repo.upsert(full_name="Test User", email="test@example.com"))
    profile.parsed_json = {
        "summary": "Python engineer",
        "skills": ["python", "fastapi", "postgres"],
        "technical": ["python", "fastapi", "docker"],
    }
    profile.inferred = {
        "primary_role": "Backend Engineer",
        "seniority": "senior",
        "years_of_experience": 7,
        "domain_expertise": ["saas"],
        "ats_readiness": 0.7,
    }

    async def run():
        svc = MatchingService(profile_repo, prefs_repo, job_repo, match_repo, llm)
        source_id = uuid.uuid4()
        job = await job_repo.upsert(
            source_id,
            RawJob(
                external_id="job-1",
                company="Acme",
                title="Senior Backend Engineer",
                description="Need Python, FastAPI, PostgreSQL, Docker. SaaS preferred.",
                url="https://acme.example/jobs/1",
                remote_type="remote",
                salary_min=140000,
                salary_max=180000,
            ),
        )
        result = await svc.match_job(str(job.id))
        return result

    res = asyncio.run(run())
    assert res is not None
    assert res.overall > 0.4
    assert res.priority in {"high", "medium", "low"}
    assert "summary" in res.explanation.model_dump()
    assert "Python" in res.explanation.summary or res.explanation.summary
