"""Report routes: read, edit, regenerate, export, version and share."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import presenters
from app.api.deps import get_current_user, get_owned_session
from app.api.serializers import iso, report_out, session_out, version_out
from app.core.config import settings
from app.db.models import ReportVersion, ResearchReport, ResearchSession, SharedReport, User
from app.db.session import get_db
from app.schemas import ApiMessage, RegenerateRequest, ReportUpdateRequest, ShareCreateRequest
from app.services.export import markdown_to_pdf, report_to_json
from app.services.report_service import regenerate_report

router = APIRouter(tags=["reports"])


async def _owned_report(report_id: str, user: User, db: AsyncSession) -> tuple[ResearchReport, ResearchSession]:
    report = await db.get(ResearchReport, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    session = await db.get(ResearchSession, report.session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this report.")
    return report, session


def _share_out(share: SharedReport) -> dict:
    return {
        "id": share.id,
        "token": share.token,
        "access": share.access,
        "url": f"{settings.frontend_origin.rstrip('/')}/share/{share.token}",
        "view_count": share.view_count,
        "created_at": iso(share.created_at),
        "expires_at": iso(share.expires_at),
    }


@router.get("/research/{session_id}/report")
async def get_report(
    session: ResearchSession = Depends(get_owned_session), db: AsyncSession = Depends(get_db)
) -> dict:
    report = (
        await db.execute(select(ResearchReport).where(ResearchReport.session_id == session.id))
    ).scalars().first()
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This session does not have a report yet. Wait for the writing stage to complete.",
        )
    shares = (
        await db.execute(select(SharedReport).where(SharedReport.report_id == report.id))
    ).scalars().all()
    payload = report_out(report, shares=[_share_out(share) for share in shares])
    payload["session"] = {
        "id": session.id,
        "question": session.question,
        "domain": session.domain,
        "depth": session.depth,
        "demo_mode": session.demo_mode,
        "quality": session.quality,
        "analysis": session.analysis,
    }
    return payload


@router.put("/reports/{report_id}")
async def update_report(
    report_id: str,
    payload: ReportUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    report, _ = await _owned_report(report_id, user, db)
    changed = False
    if payload.title is not None:
        report.title = payload.title.strip()[:300] or report.title
        changed = True
    if payload.executive_summary is not None:
        report.executive_summary = payload.executive_summary
        changed = True
    if payload.content_md is not None:
        report.content_md = payload.content_md
        report.word_count = len(payload.content_md.split())
        changed = True
    if not changed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nothing to update.")

    report.version = (report.version or 1) + 1
    report.status = "edited"
    await db.commit()
    db.add(
        ReportVersion(
            report_id=report.id,
            version=report.version,
            title=report.title,
            content_md=report.content_md,
            change_note=(payload.change_note or "Manual edit")[:240],
            created_by="user",
        )
    )
    await db.commit()
    await db.refresh(report)
    return report_out(report)


@router.post("/reports/{report_id}/regenerate")
async def regenerate(
    report_id: str,
    payload: RegenerateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    report, session = await _owned_report(report_id, user, db)
    result = await regenerate_report(
        db, session, report, section=payload.section, instructions=payload.instructions
    )
    shares = (
        await db.execute(select(SharedReport).where(SharedReport.report_id == report.id))
    ).scalars().all()
    payload_out = report_out(report, shares=[_share_out(share) for share in shares])
    payload_out.update({"regenerated": result["note"]})
    return payload_out


@router.get("/reports/{report_id}/versions")
async def list_versions(
    report_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> dict:
    report, _ = await _owned_report(report_id, user, db)
    versions = (
        await db.execute(
            select(ReportVersion)
            .where(ReportVersion.report_id == report.id)
            .order_by(ReportVersion.version.desc())
        )
    ).scalars().all()
    return {"report_id": report.id, "versions": [version_out(version) for version in versions]}


@router.get("/reports/{report_id}/export")
async def export_report(
    report_id: str,
    format: str = Query(default="markdown", pattern="^(markdown|md|json|pdf)$"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    report, session = await _owned_report(report_id, user, db)
    sources = await presenters.sources_payload(db, session.id)
    claims = await presenters.claims_payload(db, session.id)
    safe_title = "".join(ch for ch in report.title if ch.isalnum() or ch in " -_").strip()[:80] or "report"

    if format == "pdf":
        pdf_bytes = markdown_to_pdf(report.content_md, report.title)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{safe_title}.pdf"'},
        )
    if format == "json":
        structured = report_to_json(
            report_out(report),
            session_out(session),
            sources,
            claims,
        )
        return Response(
            content=structured,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_title}.json"'},
        )
    header = (
        f"# {report.title}\n\n"
        f"*Generated by ResearchFlow AI · version {report.version} · "
        f"{datetime.now(timezone.utc).date().isoformat()}*\n\n"
        + ("*Demo mode: this report was produced from labelled sample data.*\n\n" if session.demo_mode else "")
    )
    markdown = header + report.content_md
    return Response(
        content=markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_title}.md"'},
    )


@router.post("/reports/{report_id}/share")
async def create_share(
    report_id: str,
    payload: ShareCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    report, _ = await _owned_report(report_id, user, db)
    share = SharedReport(
        report_id=report.id,
        created_by=user.id,
        token=secrets.token_urlsafe(24),
        access=payload.access,
        expires_at=(
            datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days)
            if payload.expires_in_days
            else None
        ),
    )
    db.add(share)
    await db.commit()
    await db.refresh(share)
    return _share_out(share)


@router.delete("/reports/{report_id}/share/{share_id}", response_model=ApiMessage)
async def revoke_share(
    report_id: str,
    share_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApiMessage:
    report, _ = await _owned_report(report_id, user, db)
    share = await db.get(SharedReport, share_id)
    if share is None or share.report_id != report.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share link not found.")
    await db.delete(share)
    await db.commit()
    return ApiMessage(message="Share link revoked.")


@router.get("/share/{token}")
async def public_shared_report(token: str, db: AsyncSession = Depends(get_db)) -> dict:
    share = (
        await db.execute(select(SharedReport).where(SharedReport.token == token))
    ).scalars().first()
    if share is None or share.access != "link":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This shared report is unavailable.")
    if share.expires_at and share.expires_at < datetime.now(timezone.utc).replace(tzinfo=share.expires_at.tzinfo):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="This share link has expired.")

    report = await db.get(ResearchReport, share.report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This shared report is unavailable.")
    session = await db.get(ResearchSession, report.session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This shared report is unavailable.")

    share.view_count = (share.view_count or 0) + 1
    await db.commit()

    sources = await presenters.sources_payload(db, session.id)
    claims = await presenters.claims_payload(db, session.id)
    return {
        "report": report_out(report),
        "session": {
            "id": session.id,
            "question": session.question,
            "domain": session.domain,
            "depth": session.depth,
            "demo_mode": session.demo_mode,
            "quality": session.quality,
            "analysis": session.analysis,
            "completed_at": iso(session.completed_at),
        },
        "sources": sources,
        "claims": claims,
        "share": {"view_count": share.view_count, "created_at": iso(share.created_at)},
    }
