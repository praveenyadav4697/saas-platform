"""FastAPI dependency providers for services.

Each service is constructed per-request so test overrides are easy. Long-
lived resources (LLM, storage, notifier) come from `core.deps`.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.core.deps import LLMDep, NotifierDep, StorageDep
from app.domain.repositories import (
    ApplicationRepository,
    CoverLetterRepository,
    InterviewPrepRepository,
    JobRepository,
    JobSourceRepository,
    MatchRepository,
    NotificationRepository,
    PreferencesRepository,
    ProfileRepository,
    ResumeRepository,
)
from app.repositories.deps import (
    AppRepo,
    CoverLetterRepo,
    InterviewRepo,
    JobRepo,
    MatchRepo,
    NotificationRepo,
    PrefsRepo,
    ProfileRepo,
    ResumeRepo,
    SourceRepo,
)
from app.services.applicator import ApplicatorService
from app.services.cover_letter import CoverLetterService
from app.services.dashboard import DashboardService
from app.services.discovery import DiscoveryService
from app.services.interview_prep import InterviewPrepService
from app.services.matching import MatchingService
from app.services.notification import NotificationService
from app.services.profile import ProfileService
from app.services.tailoring import TailoringService
from app.services.tracker import TrackerService


def get_profile_service(
    profiles: ProfileRepo,
    prefs: PrefsRepo,
    llm: LLMDep,
    storage: StorageDep,
) -> ProfileService:
    return ProfileService(profiles, prefs, llm, storage)


def get_matching_service(
    profiles: ProfileRepo,
    prefs: PrefsRepo,
    jobs: JobRepo,
    matches: MatchRepo,
    llm: LLMDep,
) -> MatchingService:
    return MatchingService(profiles, prefs, jobs, matches, llm)


def get_tailoring_service(
    profiles: ProfileRepo,
    jobs: JobRepo,
    resumes: ResumeRepo,
    llm: LLMDep,
    storage: StorageDep,
) -> TailoringService:
    return TailoringService(profiles, jobs, resumes, llm, storage)


def get_cover_letter_service(
    profiles: ProfileRepo,
    jobs: JobRepo,
    resumes: ResumeRepo,
    letters: CoverLetterRepo,
    llm: LLMDep,
    storage: StorageDep,
) -> CoverLetterService:
    return CoverLetterService(profiles, jobs, resumes, letters, llm, storage)


def get_tracker_service(
    apps: AppRepo,
    jobs: JobRepo,
    notifications: NotificationRepo,
) -> TrackerService:
    return TrackerService(apps, jobs, notifications)


def get_discovery_service(
    sources: SourceRepo,
    jobs: JobRepo,
    notifications: NotificationRepo,
    prefs: PrefsRepo,
    profiles: ProfileRepo,
    matches: MatchRepo,
    llm: LLMDep,
    notifier: NotifierDep,
) -> DiscoveryService:
    return DiscoveryService(sources, jobs, notifications, prefs, profiles, matches, llm, notifier)


def get_interview_service(
    apps: AppRepo,
    jobs: JobRepo,
    profiles: ProfileRepo,
    repo: InterviewRepo,
    llm: LLMDep,
) -> InterviewPrepService:
    return InterviewPrepService(apps, jobs, profiles, repo, llm)


def get_applicator_service(
    jobs: JobRepo,
    apps: AppRepo,
    resumes: ResumeRepo,
    letters: CoverLetterRepo,
) -> ApplicatorService:
    return ApplicatorService(jobs, apps, resumes, letters)


def get_notification_service(
    repo: NotificationRepo,
    notifier: NotifierDep,
) -> NotificationService:
    return NotificationService(repo, notifier)


def get_dashboard_service(
    jobs: JobRepo,
    apps: AppRepo,
    matches: MatchRepo,
    notifications: NotificationRepo,
) -> DashboardService:
    return DashboardService(jobs, apps, matches, notifications)


# typed aliases for clean route signatures
ProfileSvc = Annotated[ProfileService, Depends(get_profile_service)]
MatchingSvc = Annotated[MatchingService, Depends(get_matching_service)]
TailoringSvc = Annotated[TailoringService, Depends(get_tailoring_service)]
CoverLetterSvc = Annotated[CoverLetterService, Depends(get_cover_letter_service)]
TrackerSvc = Annotated[TrackerService, Depends(get_tracker_service)]
DiscoverySvc = Annotated[DiscoveryService, Depends(get_discovery_service)]
InterviewSvc = Annotated[InterviewPrepService, Depends(get_interview_service)]
ApplicatorSvc = Annotated[ApplicatorService, Depends(get_applicator_service)]
NotificationSvc = Annotated[NotificationService, Depends(get_notification_service)]
DashboardSvc = Annotated[DashboardService, Depends(get_dashboard_service)]
