"""Persistence helpers shared by the workflow nodes and the API layer."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.enums import AgentStatus
from app.db.models import (
    Agent,
    AgentExecutionLog,
    ClaimVerification,
    ResearchClaim,
    ResearchSession,
    ResearchSource,
    ResearchTask,
)
from app.services.events import event_bus

RESEARCHER_NAMES = ["Scout", "Lumen", "Vega", "Orion", "Nova", "Echo"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def agent_blueprints(agent_count: int) -> list[dict[str, Any]]:
    blueprints: list[dict[str, Any]] = [
        {
            "name": "Atlas",
            "role": "planner",
            "description": "Decomposes the question into an actionable research plan and subtasks.",
        }
    ]
    for index in range(agent_count):
        blueprints.append(
            {
                "name": RESEARCHER_NAMES[index % len(RESEARCHER_NAMES)],
                "role": "researcher",
                "description": "Searches the web for one subtopic, extracts source-grounded findings.",
            }
        )
    blueprints.extend(
        [
            {
                "name": "Verity",
                "role": "verifier",
                "description": "Checks every claim against the passages that were actually retrieved.",
            },
            {
                "name": "Cassian",
                "role": "critic",
                "description": "Finds contradictions, bias, limitations and gaps between sources.",
            },
            {
                "name": "Quill",
                "role": "writer",
                "description": "Writes the citation-grounded research report.",
            },
            {
                "name": "Sentinel",
                "role": "qa",
                "description": "Audits completeness, citation integrity and logical consistency.",
            },
        ]
    )
    return blueprints


async def create_agents(db: AsyncSession, session_id: str, agent_count: int) -> list[Agent]:
    agents: list[Agent] = []
    for index, blueprint in enumerate(agent_blueprints(agent_count)):
        agent = Agent(
            session_id=session_id,
            name=blueprint["name"],
            role=blueprint["role"],
            description=blueprint["description"],
            status=AgentStatus.PENDING,
            order_index=index,
        )
        db.add(agent)
        agents.append(agent)
    await db.commit()
    for agent in agents:
        await db.refresh(agent)
    return agents


async def agents_by_role(db: AsyncSession, session_id: str, role: str) -> list[Agent]:
    result = await db.execute(
        select(Agent)
        .where(Agent.session_id == session_id, Agent.role == role)
        .order_by(Agent.order_index)
    )
    return list(result.scalars().all())


async def single_agent(db: AsyncSession, session_id: str, role: str) -> Agent | None:
    agents = await agents_by_role(db, session_id, role)
    return agents[0] if agents else None


async def touch_agent(
    db: AsyncSession,
    agent: Agent | None,
    *,
    status: str | None = None,
    current_task: str | None = None,
    started: bool = False,
    completed: bool = False,
    error: str | None = None,
    retries: int | None = None,
) -> Agent | None:
    if agent is None:
        return None
    if status is not None:
        agent.status = status
    if current_task is not None:
        agent.current_task = current_task
    if started:
        agent.started_at = agent.started_at or utcnow()
    if completed:
        agent.completed_at = utcnow()
    if error is not None:
        agent.error = error
    if retries is not None:
        agent.retries = retries
    await db.commit()
    return agent


async def add_log(
    db: AsyncSession,
    session_id: str,
    message: str,
    *,
    agent: Agent | None = None,
    event_type: str = "activity",
    level: str = "info",
    payload: dict[str, Any] | None = None,
    publish: bool = True,
) -> AgentExecutionLog:
    entry = AgentExecutionLog(
        session_id=session_id,
        agent_id=agent.id if agent else None,
        level=level,
        event_type=event_type,
        message=message,
        payload=payload or {},
    )
    db.add(entry)
    await db.commit()
    if publish:
        await event_bus.publish(
            session_id,
            event_type,
            {
                "message": message,
                "level": level,
                "agent_id": agent.id if agent else None,
                "agent_name": agent.name if agent else None,
                "agent_role": agent.role if agent else None,
                "payload": payload or {},
                "log_id": entry.id,
                "created_at": entry.created_at.isoformat() if entry.created_at else utcnow().isoformat(),
            },
        )
    return entry


async def session_progress(
    db: AsyncSession, session: ResearchSession, *, status: str | None = None, stage: str | None = None, progress: int | None = None
) -> None:
    if status is not None:
        session.status = status
    if stage is not None:
        session.stage = stage
    if progress is not None:
        session.progress = max(0, min(100, progress))
    session.updated_at = utcnow()
    await db.commit()
    await event_bus.publish(
        session.id,
        "session_update",
        {
            "status": session.status,
            "stage": session.stage,
            "progress": session.progress,
            "tokens_used": session.tokens_used,
            "sources_count": session.sources_count,
            "claims_count": session.claims_count,
            "iteration": session.iteration,
        },
    )


async def create_task(
    db: AsyncSession,
    session_id: str,
    *,
    title: str,
    objective: str,
    keywords: list[str],
    priority: int = 1,
    iteration: int = 1,
    order_index: int = 0,
    agent_id: str | None = None,
) -> ResearchTask:
    task = ResearchTask(
        session_id=session_id,
        title=title[:240],
        objective=objective,
        keywords=keywords[:8],
        priority=priority,
        iteration=iteration,
        order_index=order_index,
        agent_id=agent_id,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


async def list_tasks(db: AsyncSession, session_id: str) -> list[ResearchTask]:
    result = await db.execute(
        select(ResearchTask).where(ResearchTask.session_id == session_id).order_by(ResearchTask.order_index)
    )
    return list(result.scalars().all())


async def save_source(
    db: AsyncSession,
    session_id: str,
    *,
    title: str,
    url: str,
    publisher: str,
    publication_date: str | None,
    retrieval_date: str,
    snippet: str,
    extracted_text: str,
    relevance_score: float,
    is_demo: bool,
    agent_id: str | None,
    task_id: str | None,
) -> ResearchSource:
    existing = await db.execute(
        select(ResearchSource).where(ResearchSource.session_id == session_id, ResearchSource.url == url)
    )
    found = existing.scalars().first()
    if found is not None:
        return found
    source = ResearchSource(
        session_id=session_id,
        agent_id=agent_id,
        task_id=task_id,
        title=title[:400],
        url=url,
        publisher=publisher[:200],
        publication_date=publication_date,
        retrieval_date=retrieval_date,
        snippet=snippet,
        extracted_text=extracted_text,
        relevance_score=relevance_score,
        is_demo=is_demo,
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)
    return source


async def add_claim(
    db: AsyncSession,
    session_id: str,
    *,
    statement: str,
    source_ids: list[str],
    agent_id: str | None,
    task_id: str | None,
    claim_type: str = "finding",
    confidence: float = 0.0,
) -> ResearchClaim | None:
    statement = statement.strip()
    if len(statement) < 12:
        return None
    duplicate = await db.execute(
        select(ResearchClaim).where(
            ResearchClaim.session_id == session_id,
            func.lower(ResearchClaim.statement) == statement.lower(),
        )
    )
    if duplicate.scalars().first() is not None:
        return None
    claim = ResearchClaim(
        session_id=session_id,
        agent_id=agent_id,
        task_id=task_id,
        statement=statement[:1200],
        source_ids=source_ids,
        claim_type=claim_type,
        status="unverified",
        confidence=confidence,
    )
    db.add(claim)
    await db.commit()
    await db.refresh(claim)
    return claim


async def list_sources(db: AsyncSession, session_id: str) -> list[ResearchSource]:
    result = await db.execute(
        select(ResearchSource)
        .where(ResearchSource.session_id == session_id)
        .order_by(ResearchSource.created_at, ResearchSource.title)
    )
    return list(result.scalars().all())


async def list_claims(db: AsyncSession, session_id: str) -> list[ResearchClaim]:
    result = await db.execute(
        select(ResearchClaim)
        .where(ResearchClaim.session_id == session_id)
        .order_by(ResearchClaim.created_at, ResearchClaim.statement)
    )
    return list(result.scalars().all())


async def latest_verification(db: AsyncSession, claim_id: str) -> ClaimVerification | None:
    result = await db.execute(
        select(ClaimVerification)
        .where(ClaimVerification.claim_id == claim_id)
        .order_by(ClaimVerification.created_at.desc())
        .limit(1)
    )
    return result.scalars().first()


async def refresh_session_counts(db: AsyncSession, session: ResearchSession) -> None:
    sources = await db.execute(
        select(func.count()).select_from(ResearchSource).where(ResearchSource.session_id == session.id)
    )
    claims = await db.execute(
        select(func.count()).select_from(ResearchClaim).where(ResearchClaim.session_id == session.id)
    )
    session.sources_count = int(sources.scalar() or 0)
    session.claims_count = int(claims.scalar() or 0)
    await db.commit()
