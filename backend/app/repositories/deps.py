"""FastAPI dependency providers for repositories.

Wires each request to a SQLAlchemy session and hands it to a fresh repository
instance. Override `get_db` in tests to use an in-memory or transactional
session.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db
from app.repositories.sql import (
    SqlApplicationRepository,
    SqlCoverLetterRepository,
    SqlInterviewPrepRepository,
    SqlJobRepository,
    SqlJobSourceRepository,
    SqlMatchRepository,
    SqlNotificationRepository,
    SqlPreferencesRepository,
    SqlProfileRepository,
    SqlResumeRepository,
)


def get_profile_repo(s: AsyncSession = Depends(get_db)) -> SqlProfileRepository:
    return SqlProfileRepository(s)


def get_prefs_repo(s: AsyncSession = Depends(get_db)) -> SqlPreferencesRepository:
    return SqlPreferencesRepository(s)


def get_source_repo(s: AsyncSession = Depends(get_db)) -> SqlJobSourceRepository:
    return SqlJobSourceRepository(s)


def get_job_repo(s: AsyncSession = Depends(get_db)) -> SqlJobRepository:
    return SqlJobRepository(s)


def get_match_repo(s: AsyncSession = Depends(get_db)) -> SqlMatchRepository:
    return SqlMatchRepository(s)


def get_resume_repo(s: AsyncSession = Depends(get_db)) -> SqlResumeRepository:
    return SqlResumeRepository(s)


def get_cover_letter_repo(s: AsyncSession = Depends(get_db)) -> SqlCoverLetterRepository:
    return SqlCoverLetterRepository(s)


def get_app_repo(s: AsyncSession = Depends(get_db)) -> SqlApplicationRepository:
    return SqlApplicationRepository(s)


def get_interview_repo(s: AsyncSession = Depends(get_db)) -> SqlInterviewPrepRepository:
    return SqlInterviewPrepRepository(s)


def get_notification_repo(s: AsyncSession = Depends(get_db)) -> SqlNotificationRepository:
    return SqlNotificationRepository(s)


# Typed aliases for clean route signatures
ProfileRepo = Annotated[SqlProfileRepository, Depends(get_profile_repo)]
PrefsRepo = Annotated[SqlPreferencesRepository, Depends(get_prefs_repo)]
SourceRepo = Annotated[SqlJobSourceRepository, Depends(get_source_repo)]
JobRepo = Annotated[SqlJobRepository, Depends(get_job_repo)]
MatchRepo = Annotated[SqlMatchRepository, Depends(get_match_repo)]
ResumeRepo = Annotated[SqlResumeRepository, Depends(get_resume_repo)]
CoverLetterRepo = Annotated[SqlCoverLetterRepository, Depends(get_cover_letter_repo)]
AppRepo = Annotated[SqlApplicationRepository, Depends(get_app_repo)]
InterviewRepo = Annotated[SqlInterviewPrepRepository, Depends(get_interview_repo)]
NotificationRepo = Annotated[SqlNotificationRepository, Depends(get_notification_repo)]
