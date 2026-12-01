"""Builders for the richer API payloads (sources, claims, activity, snapshots)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.serializers import (
    agent_out,
    claim_out,
    iso,
    log_out,
    session_out,
    source_out,
)
from app.db.models import (
    Agent,
    AgentExecutionLog,
    ClaimVerification,
    ResearchClaim,
    ResearchSession,
    ResearchSource,
    ResearchTask,
)
from app.graph import repository as repo


async def load_agents(db: AsyncSession, session_id: str) -> list[Agent]:
    result = await db.execute(
        select(Agent).where(Agent.session_id == session_id).order_by(Agent.order_index)
    )
    return list(result.scalars().all())


async def sources_payload(db: AsyncSession, session_id: str) -> list[dict[str, Any]]:
    sources = await repo.list_sources(db, session_id)
    agents = {agent.id: agent.name for agent in await load_agents(db, session_id)}
    tasks = {task.id: task.title for task in await repo.list_tasks(db, session_id)}
    claims = await repo.list_claims(db, session_id)

    claims_by_source: dict[str, list[str]] = {}
    for claim in claims:
        for source_id in claim.source_ids or []:
            claims_by_source.setdefault(source_id, []).append(claim.id)

    return [
        source_out(
            source,
            index=index,
            agent_name=agents.get(source.agent_id or ""),
            task_title=tasks.get(source.task_id or ""),
            claim_ids=claims_by_source.get(source.id, []),
        )
        for index, source in enumerate(sources, start=1)
    ]


async def claims_payload(db: AsyncSession, session_id: str) -> list[dict[str, Any]]:
    claims = await repo.list_claims(db, session_id)
    sources = await repo.list_sources(db, session_id)
    index_by_id = {source.id: index for index, source in enumerate(sources, start=1)}
    agents = {agent.id: agent.name for agent in await load_agents(db, session_id)}
    tasks = {task.id: task.title for task in await repo.list_tasks(db, session_id)}

    verifications = (
        await db.execute(
            select(ClaimVerification)
            .where(ClaimVerification.session_id == session_id)
            .order_by(ClaimVerification.created_at)
        )
    ).scalars().all()
    latest: dict[str, ClaimVerification] = {}
    for verification in verifications:
        latest[verification.claim_id] = verification

    return [
        claim_out(
            claim,
            source_indexes=[index_by_id[sid] for sid in (claim.source_ids or []) if sid in index_by_id],
            verification=latest.get(claim.id),
            agent_name=agents.get(claim.agent_id or ""),
            task_title=tasks.get(claim.task_id or ""),
        )
        for claim in claims
    ]


async def activity_payload(db: AsyncSession, session_id: str, limit: int = 120) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(AgentExecutionLog)
            .where(AgentExecutionLog.session_id == session_id)
            .order_by(AgentExecutionLog.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    agents = {agent.id: agent for agent in await load_agents(db, session_id)}
    entries = []
    for entry in reversed(rows):
        agent = agents.get(entry.agent_id or "")
        entries.append(log_out(entry, agent.name if agent else None, agent.role if agent else None))
    return entries


async def tasks_payload(db: AsyncSession, session_id: str) -> list[dict[str, Any]]:
    tasks = await repo.list_tasks(db, session_id)
    agents = {agent.id: agent.name for agent in await load_agents(db, session_id)}
    return [
        {
            "id": task.id,
            "title": task.title,
            "objective": task.objective,
            "keywords": task.keywords or [],
            "status": task.status,
            "priority": task.priority,
            "iteration": task.iteration,
            "order_index": task.order_index,
            "agent_id": task.agent_id,
            "agent_name": agents.get(task.agent_id or ""),
            "findings_summary": task.findings_summary,
            "sources_found": task.sources_found,
            "error": task.error,
            "started_at": iso(task.started_at),
            "completed_at": iso(task.completed_at),
        }
        for task in tasks
    ]


async def session_snapshot(db: AsyncSession, session: ResearchSession) -> dict[str, Any]:
    agents = await load_agents(db, session.id)
    return {
        "session": session_out(session),
        "agents": [agent_out(agent) for agent in agents],
        "tasks": await tasks_payload(db, session.id),
        "sources": await sources_payload(db, session.id),
        "claims": await claims_payload(db, session.id),
        "activity": await activity_payload(db, session.id, limit=60),
    }


async def research_tasks(db: AsyncSession, session_id: str) -> list[ResearchTask]:
    return await repo.list_tasks(db, session_id)


__all__ = [
    "load_agents",
    "sources_payload",
    "claims_payload",
    "activity_payload",
    "tasks_payload",
    "session_snapshot",
    "research_tasks",
    "ResearchSource",
    "ResearchClaim",
]
