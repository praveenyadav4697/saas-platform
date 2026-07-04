"""Dashboard service.

Aggregates counts and recent activity for the home page. Doesn't do any
business logic — just reads.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.domain.repositories import (
    ApplicationRepository,
    JobRepository,
    MatchRepository,
    NotificationRepository,
)


class DashboardService:
    def __init__(
        self,
        jobs: JobRepository,
        apps: ApplicationRepository,
        matches: MatchRepository,
        notifications: NotificationRepository,
    ) -> None:
        self.jobs = jobs
        self.apps = apps
        self.matches = matches
        self.notifications = notifications

    async def summary(self) -> dict:
        from app.db.session import async_session_factory
        from sqlalchemy import select, func
        from app.db import models as orm

        async with async_session_factory() as s:
            total_jobs = int((await s.execute(select(func.count(orm.Job.id)))).scalar_one())
            high_priority = int(
                (await s.execute(select(func.count(orm.MatchScore.id)).where(orm.MatchScore.priority == "high"))).scalar_one()
            )
            apps_total = int((await s.execute(select(func.count(orm.Application.id)))).scalar_one())
            interviews = int(
                (await s.execute(
                    select(func.count(orm.Application.id)).where(orm.Application.state == orm.ApplicationState.interview)
                )).scalar_one()
            )
            offers = int(
                (await s.execute(
                    select(func.count(orm.Application.id)).where(orm.Application.state == orm.ApplicationState.offer)
                )).scalar_one()
            )
            rejections = int(
                (await s.execute(
                    select(func.count(orm.Application.id)).where(orm.Application.state == orm.ApplicationState.rejected)
                )).scalar_one()
            )
            by_state_rows = (await s.execute(select(orm.Application.state, func.count(orm.Application.id)).group_by(orm.Application.state))).all()
            recent = (await s.execute(
                select(orm.Job).order_by(orm.Job.first_seen_at.desc()).limit(5)
            )).scalars().all()
            recent_activity = [
                {
                    "type": "job_seen",
                    "job_id": str(j.id),
                    "company": j.company,
                    "title": j.title,
                    "at": j.first_seen_at.isoformat() if j.first_seen_at else None,
                }
                for j in recent
            ]

        return {
            "total_jobs": total_jobs,
            "high_priority_jobs": high_priority,
            "total_applications": apps_total,
            "interviews_scheduled": interviews,
            "offers": offers,
            "rejections": rejections,
            "by_state": {state.value if hasattr(state, "value") else state: count for state, count in by_state_rows},
            "recent_activity": recent_activity,
        }
