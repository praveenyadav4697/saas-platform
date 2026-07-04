"""Tiny helper for tests that need an async-session-equivalent."""

from __future__ import annotations

from tests.fakes import (
    FakeLLM,
    InMemoryJobRepo,
    InMemoryMatchRepo,
    InMemoryPrefsRepo,
    InMemoryProfileRepo,
)


def make_match_svc():
    profile_repo = InMemoryProfileRepo()
    prefs_repo = InMemoryPrefsRepo(profile_repo)
    job_repo = InMemoryJobRepo()
    match_repo = InMemoryMatchRepo()
    llm = FakeLLM()
    return profile_repo, prefs_repo, job_repo, match_repo, llm
