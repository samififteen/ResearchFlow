"""Research session routes: start, list, monitor, cancel, resume, live stream."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api import presenters
from app.api.deps import enforce_user_quota, get_current_user, get_owned_session
from app.api.serializers import agent_out, loaded_report, session_out
from app.core.config import settings
from app.core.security import decode_access_token
from app.db.enums import Depth, SessionStatus
from app.db.models import ResearchSession, User, UserSettings
from app.db.session import SessionLocal, get_db
from app.graph import repository as repo
from app.schemas import PaginatedSessions, ResearchListItem, ResearchStartRequest
from app.services import runner
from app.services.events import event_bus

router = APIRouter(prefix="/research", tags=["research"])

TERMINAL = {SessionStatus.COMPLETED, SessionStatus.FAILED, SessionStatus.CANCELLED}


def _list_item(session: ResearchSession) -> ResearchListItem:
    return ResearchListItem(
        id=session.id,
        question=session.question,
        domain=session.domain,
        depth=session.depth,
        status=session.status,
        stage=session.stage,
        progress=session.progress,
        sources_count=session.sources_count,
        claims_count=session.claims_count,
        demo_mode=session.demo_mode,
        created_at=session.created_at,
        completed_at=session.completed_at,
        report_id=(report.id if (report := loaded_report(session)) else None),
        report_title=(report.title if report else None),
        quality_score=(session.quality or {}).get("score"),
    )


@router.post("/start", status_code=status.HTTP_201_CREATED)
async def start_research(
    payload: ResearchStartRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_user_quota(user)

    user_settings = (
        await db.execute(select(UserSettings).where(UserSettings.user_id == user.id))
    ).scalars().first()
    preset = Depth.preset(payload.depth)
    agent_count = min(payload.agent_count or preset["agents"], settings.max_agents)

    session = ResearchSession(
        user_id=user.id,
        question=payload.question,
        depth=payload.depth,
        status=SessionStatus.PENDING,
        stage="queued",
        progress=0,
        agent_count=agent_count,
        time_budget_seconds=payload.time_budget_seconds,
        preferred_sources=payload.preferred_sources,
        config={
            "preset": preset,
            "llm_model": payload.llm_model or (user_settings.llm_model if user_settings else None),
            "max_iterations": preset["iterations"],
            "max_revisions": preset["revisions"],
        },
        demo_mode=settings.demo_mode,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    await repo.create_agents(db, session.id, agent_count)
    await runner.start_research(session.id)
    await db.refresh(session)
    return session_out(session)


@router.get("", response_model=PaginatedSessions)
async def list_sessions(
    q: str | None = Query(default=None, max_length=200),
    status_filter: str | None = Query(default=None, alias="status", max_length=30),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedSessions:
    conditions = [ResearchSession.user_id == user.id]
    if q:
        like = f"%{q.strip().lower()}%"
        conditions.append(
            or_(
                func.lower(ResearchSession.question).like(like),
                func.lower(ResearchSession.domain).like(like),
            )
        )
    if status_filter and status_filter != "all":
        conditions.append(ResearchSession.status == status_filter)

    total = int(
        (await db.execute(select(func.count()).select_from(ResearchSession).where(*conditions))).scalar() or 0
    )
    rows = (
        await db.execute(
            select(ResearchSession)
            .options(selectinload(ResearchSession.report))
            .where(*conditions)
            .order_by(ResearchSession.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return PaginatedSessions(
        items=[_list_item(session) for session in rows], total=total, page=page, page_size=page_size
    )


@router.get("/{session_id}")
async def get_session(
    session: ResearchSession = Depends(get_owned_session), db: AsyncSession = Depends(get_db)
) -> dict:
    return await presenters.session_snapshot(db, session)


@router.post("/{session_id}/cancel")
async def cancel_session(
    session: ResearchSession = Depends(get_owned_session), db: AsyncSession = Depends(get_db)
) -> dict:
    if session.status in TERMINAL:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This session has already finished.")
    cancelled = await runner.cancel_research(session.id)
    if not cancelled:
        session.status = SessionStatus.CANCELLED
        session.stage = "cancelled"
        session.completed_at = datetime.now(timezone.utc)
        session.error = "Cancelled by user."
        await db.commit()
        await repo.add_log(db, session.id, "Session cancelled (it was not actively running).", event_type="session_cancelled", level="warning")
    await db.refresh(session)
    return session_out(session)


@router.post("/{session_id}/resume")
async def resume_session(
    session: ResearchSession = Depends(get_owned_session),
    user: User = Depends(get_current_user),
) -> dict:
    await enforce_user_quota(user)
    if session.status == SessionStatus.COMPLETED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Completed sessions cannot be resumed.")
    started = await runner.resume_research(session.id)
    if not started:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The session is already running.")
    async with SessionLocal() as db:
        refreshed = await db.get(ResearchSession, session.id)
        return session_out(refreshed or session)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session: ResearchSession = Depends(get_owned_session), db: AsyncSession = Depends(get_db)
) -> None:
    await runner.cancel_research(session.id)
    await db.delete(session)
    await db.commit()


@router.get("/{session_id}/agents")
async def get_agents(
    session: ResearchSession = Depends(get_owned_session), db: AsyncSession = Depends(get_db)
) -> dict:
    agents = await presenters.load_agents(db, session.id)
    return {
        "session_id": session.id,
        "agents": [agent_out(agent) for agent in agents],
    }


@router.get("/{session_id}/tasks")
async def get_tasks(
    session: ResearchSession = Depends(get_owned_session), db: AsyncSession = Depends(get_db)
) -> dict:
    return {"session_id": session.id, "tasks": await presenters.tasks_payload(db, session.id)}


@router.get("/{session_id}/activity")
async def get_activity(
    session: ResearchSession = Depends(get_owned_session),
    limit: int = Query(default=150, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return {"session_id": session.id, "activity": await presenters.activity_payload(db, session.id, limit)}


@router.get("/{session_id}/sources")
async def get_sources(
    session: ResearchSession = Depends(get_owned_session), db: AsyncSession = Depends(get_db)
) -> dict:
    return {"session_id": session.id, "sources": await presenters.sources_payload(db, session.id)}


@router.get("/{session_id}/claims")
async def get_claims(
    session: ResearchSession = Depends(get_owned_session),
    verdict: str | None = Query(default=None, max_length=30),
    db: AsyncSession = Depends(get_db),
) -> dict:
    claims = await presenters.claims_payload(db, session.id)
    if verdict and verdict != "all":
        claims = [claim for claim in claims if claim["status"] == verdict]
    return {
        "session_id": session.id,
        "claims": claims,
        "counts": _verdict_counts(await presenters.claims_payload(db, session.id)),
    }


def _verdict_counts(claims: list[dict]) -> dict[str, int]:
    counts = {"verified": 0, "partially_supported": 0, "unsupported": 0, "contradictory": 0, "unverified": 0}
    for claim in claims:
        counts[claim["status"]] = counts.get(claim["status"], 0) + 1
    return counts


def _sse(event: str, payload: dict, timestamp: str | None = None) -> str:
    body = json.dumps(
        {"type": event, "timestamp": timestamp or datetime.now(timezone.utc).isoformat(), "data": payload}
    )
    return f"event: {event}\ndata: {body}\n\n"


@router.get("/{session_id}/stream")
async def stream_session(
    request: Request,
    session: ResearchSession = Depends(get_owned_session),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    snapshot = await presenters.session_snapshot(db, session)

    async def event_generator():
        queue = await event_bus.queue_for(session.id)
        try:
            yield _sse("session_snapshot", snapshot)
            if session.status in TERMINAL:
                yield _sse("stream_end", {"status": session.status})
                return
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                yield _sse(event["type"], event["data"], event.get("timestamp"))
                if event["type"] == "session_update" and event["data"].get("status") in TERMINAL:
                    yield _sse("stream_end", {"status": event["data"].get("status")})
                    break
        finally:
            await event_bus.unsubscribe(session.id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.websocket("/{session_id}/ws")
async def websocket_session(websocket: WebSocket, session_id: str, token: str | None = Query(default=None)) -> None:
    await websocket.accept()
    try:
        payload = decode_access_token(token or "")
        user_id = payload.get("sub")
    except HTTPException:
        await websocket.close(code=4401)
        return

    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        if session is None or session.user_id != user_id:
            await websocket.close(code=4403)
            return
        snapshot = await presenters.session_snapshot(db, session)
        terminal = session.status in TERMINAL

    await websocket.send_json({"type": "session_snapshot", "data": snapshot})
    if terminal:
        await websocket.send_json({"type": "stream_end", "data": {"status": session.status}})
        await websocket.close()
        return

    queue = await event_bus.queue_for(session_id)
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=20)
                await websocket.send_json(event)
                if event["type"] == "session_update" and event["data"].get("status") in TERMINAL:
                    await websocket.send_json({"type": "stream_end", "data": event["data"]})
                    break
            except TimeoutError:
                await websocket.send_json({"type": "ping", "data": {}})
    except WebSocketDisconnect:
        pass
    finally:
        await event_bus.unsubscribe(session_id, queue)
        try:
            await websocket.close()
        except RuntimeError:
            pass
