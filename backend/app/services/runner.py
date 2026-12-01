"""Session runner: boots, tracks and cancels LangGraph research executions."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.core.config import settings
from app.db.enums import AgentStatus, SessionStatus
from app.db.models import Agent, ResearchSession
from app.db.session import SessionLocal
from app.graph import repository as repo
from app.graph.context import (
    BudgetExceeded,
    PipelineRuntime,
    ResearchCancelled,
    register_runtime,
    unregister_runtime,
)
from app.graph.workflow import compiled_graph
from app.llm.factory import get_llm_client
from app.search.factory import get_search_provider
from app.services.events import event_bus

logger = logging.getLogger("researchflow.runner")

_TASKS: dict[str, asyncio.Task] = {}


def is_running(session_id: str) -> bool:
    task = _TASKS.get(session_id)
    return bool(task and not task.done())


async def start_research(session_id: str) -> None:
    """Launch the pipeline for an existing session row (idempotent)."""
    if is_running(session_id):
        return

    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        if session is None:
            return
        agent_count = int(session.agent_count or 3)
        question = session.question
        depth = session.depth
        user_id = session.user_id
        preferred = list(session.preferred_sources or [])
        budget = int(session.time_budget_seconds or 300)
        demo = settings.demo_mode
        model_override = (session.config or {}).get("llm_model")

    runtime = PipelineRuntime(
        session_id=session_id,
        user_id=user_id,
        llm=get_llm_client(model_override),
        search=get_search_provider(),
        demo_mode=demo,
        agent_count=agent_count,
        time_budget_seconds=budget,
        preferred_sources=preferred,
    )
    register_runtime(runtime)

    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        session.demo_mode = demo
        session.started_at = session.started_at or datetime.now(timezone.utc)
        session.status = SessionStatus.PLANNING
        session.stage = "planning"
        session.progress = max(2, session.progress or 0)
        await db.commit()
        await repo.add_log(
            db,
            session_id,
            "Research session started."
            + (" Running in demo mode with labelled sample providers." if demo else " Live providers active."),
            event_type="session_started",
            payload={"depth": depth, "agents": agent_count, "demo_mode": demo},
        )
        await repo.session_progress(db, session, status=SessionStatus.PLANNING, stage="planning", progress=4)

    task = asyncio.create_task(_execute(runtime, question, depth), name=f"research:{session_id}")
    runtime.task_handle = task
    _TASKS[session_id] = task


async def _execute(runtime: PipelineRuntime, question: str, depth: str) -> None:
    initial_state: dict[str, Any] = {
        "session_id": runtime.session_id,
        "user_id": runtime.user_id,
        "question": question,
        "depth": depth,
        "iteration": 0,
        "revisions": 0,
        "fallbacks": [],
    }
    try:
        await asyncio.wait_for(
            compiled_graph.ainvoke(initial_state, config={"recursion_limit": 60}),
            timeout=settings.session_hard_timeout_seconds,
        )
    except ResearchCancelled:
        await _finalise_cancelled(runtime.session_id)
    except BudgetExceeded:
        await _finalise_failed(runtime.session_id, "The research time budget was exhausted before completion.")
    except TimeoutError:
        await _finalise_failed(runtime.session_id, "The research session hit the hard execution timeout.")
    except Exception as exc:  # noqa: BLE001 - surface pipeline failures to the UI
        logger.exception("Research pipeline failed for %s", runtime.session_id)
        await _finalise_failed(runtime.session_id, f"{exc.__class__.__name__}: {exc}")
    finally:
        unregister_runtime(runtime.session_id)
        _TASKS.pop(runtime.session_id, None)


async def _finalise_cancelled(session_id: str) -> None:
    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        if session is None:
            return
        session.status = SessionStatus.CANCELLED
        session.stage = "cancelled"
        session.error = "Cancelled by user."
        session.completed_at = datetime.now(timezone.utc)
        await db.commit()
        agents = (await db.execute(select(Agent).where(Agent.session_id == session_id))).scalars().all()
        for agent in agents:
            if agent.status == AgentStatus.RUNNING:
                agent.status = AgentStatus.FAILED
                agent.error = "Cancelled by user."
                agent.completed_at = datetime.now(timezone.utc)
        await db.commit()
        await repo.add_log(db, session_id, "Research session cancelled.", event_type="session_cancelled", level="warning")
        await repo.session_progress(db, session, status=SessionStatus.CANCELLED, stage="cancelled")


async def _finalise_failed(session_id: str, message: str) -> None:
    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        if session is None:
            return
        session.status = SessionStatus.FAILED
        session.stage = "failed"
        session.error = message[:1000]
        session.completed_at = datetime.now(timezone.utc)
        await db.commit()
        agents = (await db.execute(select(Agent).where(Agent.session_id == session_id))).scalars().all()
        for agent in agents:
            if agent.status == AgentStatus.RUNNING:
                agent.status = AgentStatus.FAILED
                agent.error = message[:400]
                agent.completed_at = datetime.now(timezone.utc)
        await db.commit()
        await repo.add_log(db, session_id, f"Research failed: {message}", event_type="error", level="error")
        await repo.session_progress(db, session, status=SessionStatus.FAILED, stage="failed")


async def cancel_research(session_id: str) -> bool:
    task = _TASKS.get(session_id)
    if not task or task.done():
        return False
    from app.graph.context import get_runtime

    try:
        get_runtime(session_id).cancel_event.set()
    except RuntimeError:
        task.cancel()
        return True
    return True


async def resume_research(session_id: str) -> bool:
    if is_running(session_id):
        return False
    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        if session is None:
            return False
        if session.status in (SessionStatus.COMPLETED, SessionStatus.CANCELLED):
            return False
        session.status = SessionStatus.PLANNING
        session.stage = "planning"
        session.error = None
        await db.commit()
        agents = (await db.execute(select(Agent).where(Agent.session_id == session_id))).scalars().all()
        for agent in agents:
            if agent.status in (AgentStatus.RUNNING, AgentStatus.FAILED):
                agent.status = AgentStatus.PENDING
                agent.error = None
                agent.completed_at = None
        await db.commit()
    await start_research(session_id)
    return True


async def recover_interrupted_sessions() -> int:
    """Mark sessions left running by a previous process so they can be resumed."""
    async with SessionLocal() as db:
        result = await db.execute(
            select(ResearchSession).where(
                ResearchSession.status.in_(
                    [
                        SessionStatus.PLANNING,
                        SessionStatus.RESEARCHING,
                        SessionStatus.VERIFYING,
                        SessionStatus.ANALYZING,
                        SessionStatus.WRITING,
                        SessionStatus.REVIEWING,
                        SessionStatus.REVISING,
                    ]
                )
            )
        )
        sessions = list(result.scalars().all())
        for session in sessions:
            if is_running(session.id):
                continue
            session.status = SessionStatus.FAILED
            session.stage = "failed"
            session.error = "Interrupted by a server restart. Resume the session to continue."
        await db.commit()
        if sessions:
            await event_bus.publish(
                "*",
                "recovery",
                {"sessions": [session.id for session in sessions]},
            )
        return len(sessions)
