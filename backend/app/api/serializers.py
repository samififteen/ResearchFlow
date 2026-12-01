"""Response serialisers shared by the API routers."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.db.models import (
    Agent,
    AgentExecutionLog,
    ClaimVerification,
    ReportVersion,
    ResearchClaim,
    ResearchReport,
    ResearchSession,
    ResearchSource,
)


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def agent_out(agent: Agent) -> dict[str, Any]:
    return {
        "id": agent.id,
        "name": agent.name,
        "role": agent.role,
        "description": agent.description,
        "status": agent.status,
        "current_task": agent.current_task,
        "order_index": agent.order_index,
        "sources_count": agent.sources_count,
        "claims_count": agent.claims_count,
        "retries": agent.retries,
        "tokens_used": agent.tokens_used,
        "error": agent.error,
        "started_at": iso(agent.started_at),
        "completed_at": iso(agent.completed_at),
    }


def loaded_report(session: ResearchSession):
    """Return the report only when it is already eager-loaded.

    Touching ``session.report`` inside an async request would trigger a lazy
    load (and a MissingGreenlet error), so callers use this instead.
    """
    return session.__dict__.get("report")


def session_out(session: ResearchSession, *, include_report: bool = False) -> dict[str, Any]:
    report = loaded_report(session)
    payload: dict[str, Any] = {
        "id": session.id,
        "question": session.question,
        "domain": session.domain,
        "depth": session.depth,
        "status": session.status,
        "stage": session.stage,
        "progress": session.progress,
        "agent_count": session.agent_count,
        "time_budget_seconds": session.time_budget_seconds,
        "preferred_sources": session.preferred_sources or [],
        "plan": session.plan,
        "analysis": session.analysis,
        "quality": session.quality,
        "error": session.error,
        "demo_mode": session.demo_mode,
        "tokens_used": session.tokens_used,
        "sources_count": session.sources_count,
        "claims_count": session.claims_count,
        "iteration": session.iteration,
        "started_at": iso(session.started_at),
        "completed_at": iso(session.completed_at),
        "created_at": iso(session.created_at),
        "updated_at": iso(session.updated_at),
        "report_id": report.id if report else None,
        "report_title": report.title if report else None,
    }
    if include_report and report:
        payload["report"] = report_out(report)
    return payload


def source_out(
    source: ResearchSource,
    *,
    index: int | None = None,
    agent_name: str | None = None,
    task_title: str | None = None,
    claim_ids: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": source.id,
        "index": index,
        "title": source.title,
        "url": source.url,
        "publisher": source.publisher,
        "publication_date": source.publication_date,
        "retrieval_date": source.retrieval_date,
        "snippet": source.snippet,
        "relevance_score": source.relevance_score,
        "is_demo": source.is_demo,
        "agent_id": source.agent_id,
        "agent_name": agent_name,
        "task_title": task_title,
        "claim_ids": claim_ids or [],
        "created_at": iso(source.created_at),
    }


def claim_out(
    claim: ResearchClaim,
    *,
    source_indexes: list[int] | None = None,
    verification: ClaimVerification | None = None,
    agent_name: str | None = None,
    task_title: str | None = None,
) -> dict[str, Any]:
    return {
        "id": claim.id,
        "statement": claim.statement,
        "status": claim.status,
        "confidence": claim.confidence,
        "claim_type": claim.claim_type,
        "source_ids": claim.source_ids or [],
        "source_indexes": source_indexes or [],
        "agent_name": agent_name,
        "task_title": task_title,
        "verification": {
            "verdict": verification.verdict,
            "confidence": verification.confidence,
            "explanation": verification.explanation,
            "supported_by": verification.supported_by or [],
            "contradicts": verification.contradicts or [],
            "created_at": iso(verification.created_at),
        }
        if verification
        else None,
        "created_at": iso(claim.created_at),
    }


def report_out(report: ResearchReport, *, shares: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    payload = {
        "id": report.id,
        "session_id": report.session_id,
        "title": report.title,
        "executive_summary": report.executive_summary,
        "content_md": report.content_md,
        "sections": report.sections or [],
        "word_count": report.word_count,
        "version": report.version,
        "status": report.status,
        "created_at": iso(report.created_at),
        "updated_at": iso(report.updated_at),
    }
    if shares is not None:
        payload["shares"] = shares
    return payload


def version_out(version: ReportVersion) -> dict[str, Any]:
    return {
        "id": version.id,
        "version": version.version,
        "title": version.title,
        "content_md": version.content_md,
        "change_note": version.change_note,
        "created_by": version.created_by,
        "created_at": iso(version.created_at),
    }


def log_out(entry: AgentExecutionLog, agent_name: str | None = None, agent_role: str | None = None) -> dict[str, Any]:
    return {
        "id": entry.id,
        "level": entry.level,
        "event_type": entry.event_type,
        "message": entry.message,
        "payload": entry.payload or {},
        "agent_id": entry.agent_id,
        "agent_name": agent_name,
        "agent_role": agent_role,
        "created_at": iso(entry.created_at),
    }
