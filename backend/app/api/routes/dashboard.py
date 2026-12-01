"""Aggregated dashboard metrics."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.api.serializers import iso, loaded_report
from app.db.enums import ClaimStatus, SessionStatus
from app.db.models import ResearchClaim, ResearchReport, ResearchSession, ResearchSource, User
from app.db.session import get_db

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats")
async def stats(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    session_filter = ResearchSession.user_id == user.id

    total_sessions = int(
        (await db.execute(select(func.count()).select_from(ResearchSession).where(session_filter))).scalar() or 0
    )
    by_status = {
        status: int(count)
        for status, count in (
            await db.execute(
                select(ResearchSession.status, func.count())
                .where(session_filter)
                .group_by(ResearchSession.status)
            )
        ).all()
    }
    completed = by_status.get(SessionStatus.COMPLETED, 0)

    reports = int(
        (
            await db.execute(
                select(func.count())
                .select_from(ResearchReport)
                .join(ResearchSession, ResearchReport.session_id == ResearchSession.id)
                .where(session_filter)
            )
        ).scalar()
        or 0
    )
    sources = int(
        (
            await db.execute(
                select(func.count())
                .select_from(ResearchSource)
                .join(ResearchSession, ResearchSource.session_id == ResearchSession.id)
                .where(session_filter)
            )
        ).scalar()
        or 0
    )
    claims_total = int(
        (
            await db.execute(
                select(func.count())
                .select_from(ResearchClaim)
                .join(ResearchSession, ResearchClaim.session_id == ResearchSession.id)
                .where(session_filter)
            )
        ).scalar()
        or 0
    )
    verdict_rows = (
        await db.execute(
            select(ResearchClaim.status, func.count())
            .join(ResearchSession, ResearchClaim.session_id == ResearchSession.id)
            .where(session_filter)
            .group_by(ResearchClaim.status)
        )
    ).all()
    verdicts = {status: int(count) for status, count in verdict_rows}
    verified = verdicts.get(ClaimStatus.VERIFIED, 0)

    durations = (
        await db.execute(
            select(ResearchSession.started_at, ResearchSession.completed_at).where(
                session_filter, ResearchSession.completed_at.is_not(None)
            )
        )
    ).all()
    average_minutes = 0.0
    if durations:
        total_seconds = sum(
            (completed_at - started_at).total_seconds()
            for started_at, completed_at in durations
            if started_at and completed_at
        )
        average_minutes = round(total_seconds / len(durations) / 60, 1)

    since = datetime.now(timezone.utc) - timedelta(days=13)
    daily_rows = (
        await db.execute(
            select(func.date(ResearchSession.created_at), func.count())
            .where(session_filter, ResearchSession.created_at >= since)
            .group_by(func.date(ResearchSession.created_at))
        )
    ).all()
    daily_counts = {str(day): int(count) for day, count in daily_rows}
    activity = []
    for offset in range(14):
        day = (datetime.now(timezone.utc) - timedelta(days=13 - offset)).date().isoformat()
        activity.append({"date": day, "sessions": daily_counts.get(day, 0)})

    recent_rows = (
        await db.execute(
            select(ResearchSession)
            .options(selectinload(ResearchSession.report))
            .where(session_filter)
            .order_by(ResearchSession.created_at.desc())
            .limit(5)
        )
    ).scalars().all()
    recent = [
        {
            "id": session.id,
            "question": session.question,
            "status": session.status,
            "depth": session.depth,
            "progress": session.progress,
            "sources_count": session.sources_count,
            "claims_count": session.claims_count,
            "created_at": iso(session.created_at),
            "completed_at": iso(session.completed_at),
            "report_id": (report.id if (report := loaded_report(session)) else None),
            "demo_mode": session.demo_mode,
        }
        for session in recent_rows
    ]

    domain_rows = (
        await db.execute(
            select(ResearchSession.domain, func.count())
            .where(session_filter)
            .group_by(ResearchSession.domain)
            .order_by(func.count().desc())
            .limit(5)
        )
    ).all()

    return {
        "totals": {
            "sessions": total_sessions,
            "completed": completed,
            "reports": reports,
            "sources": sources,
            "claims": claims_total,
            "verified_claims": verified,
            "average_minutes": average_minutes,
            "in_progress": sum(
                count
                for status, count in by_status.items()
                if status not in {SessionStatus.COMPLETED, SessionStatus.FAILED, SessionStatus.CANCELLED}
            ),
        },
        "status_breakdown": by_status,
        "verdicts": {
            "verified": verdicts.get(ClaimStatus.VERIFIED, 0),
            "partially_supported": verdicts.get(ClaimStatus.PARTIAL, 0),
            "unsupported": verdicts.get(ClaimStatus.UNSUPPORTED, 0),
            "contradictory": verdicts.get(ClaimStatus.CONTRADICTORY, 0),
            "unverified": max(0, claims_total - sum(verdicts.values())),
        },
        "activity": activity,
        "recent": recent,
        "domains": [{"domain": domain or "General", "count": int(count)} for domain, count in domain_rows],
        "top_publishers": [],
        "demo_mode": bool(getattr(user, "is_demo", False)),
    }
