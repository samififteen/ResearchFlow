"""Database integrity: cascades, isolation, dashboard aggregates and settings."""

from __future__ import annotations

from sqlalchemy import func, select

from app.db.models import (
    Agent,
    AgentExecutionLog,
    ClaimVerification,
    ReportVersion,
    ResearchClaim,
    ResearchReport,
    ResearchSession,
    ResearchSource,
    User,
)
from app.db.session import SessionLocal
from app.graph import repository as repo
from tests.helpers import start_session, wait_for_completion


async def test_session_delete_cascades_to_children(client, auth):
    session = await start_session(client, auth["headers"], depth="quick", agent_count=1)
    await wait_for_completion(client, auth["headers"], session["id"])
    session_id = session["id"]

    async with SessionLocal() as db:
        report = (
            await db.execute(select(ResearchReport).where(ResearchReport.session_id == session_id))
        ).scalars().first()
        assert report is not None
        report_id = report.id

    deleted = await client.delete(f"/api/research/{session_id}", headers=auth["headers"])
    assert deleted.status_code == 204

    async with SessionLocal() as db:
        for model, column in (
            (ResearchSession, ResearchSession.id),
            (ResearchSource, ResearchSource.session_id),
            (ResearchClaim, ResearchClaim.session_id),
            (Agent, Agent.session_id),
            (AgentExecutionLog, AgentExecutionLog.session_id),
            (ClaimVerification, ClaimVerification.session_id),
            (ResearchReport, ResearchReport.session_id),
        ):
            count = int(
                (await db.execute(select(func.count()).select_from(model).where(column == session_id))).scalar()
                or 0
            )
            assert count == 0, f"{model.__tablename__} rows leaked after session delete"
        versions = int(
            (await db.execute(select(func.count()).select_from(ReportVersion).where(ReportVersion.report_id == report_id))).scalar()
            or 0
        )
        assert versions == 0


async def test_user_deletion_cascades(client, auth):
    await start_session(client, auth["headers"], depth="quick", agent_count=1)
    user_id = auth["user"]["id"]
    async with SessionLocal() as db:
        user = await db.get(User, user_id)
        assert user is not None
        await db.delete(user)
        await db.commit()
        remaining = int(
            (await db.execute(select(func.count()).select_from(ResearchSession).where(ResearchSession.user_id == user_id))).scalar()
            or 0
        )
        assert remaining == 0


async def test_dashboard_aggregates(client, auth):
    await start_session(client, auth["headers"], depth="quick", agent_count=1)
    session_id = None
    async with SessionLocal() as db:
        session_id = (
            await db.execute(select(ResearchSession.id).where(ResearchSession.user_id == auth["user"]["id"]))
        ).scalars().first()
    await wait_for_completion(client, auth["headers"], session_id, timeout=150)

    stats = await client.get("/api/dashboard/stats", headers=auth["headers"])
    assert stats.status_code == 200
    body = stats.json()
    assert body["totals"]["sessions"] == 1
    assert body["totals"]["completed"] == 1
    assert body["totals"]["reports"] == 1
    assert body["totals"]["sources"] > 0
    assert len(body["activity"]) == 14
    assert sum(item["sessions"] for item in body["activity"]) == 1
    assert body["recent"][0]["id"] == session_id


async def test_settings_roundtrip(client, auth):
    initial = await client.get("/api/settings", headers=auth["headers"])
    assert initial.status_code == 200
    assert initial.json()["providers"]["demo_mode"] is True

    updated = await client.put(
        "/api/settings",
        headers=auth["headers"],
        json={"default_depth": "deep", "default_agent_count": 4, "preferred_sources": ["arXiv"]},
    )
    assert updated.status_code == 200
    payload = updated.json()["settings"]
    assert payload["default_depth"] == "deep"
    assert payload["default_agent_count"] == 4
    assert payload["preferred_sources"] == ["arXiv"]

    refetched = await client.get("/api/settings", headers=auth["headers"])
    assert refetched.json()["settings"]["default_depth"] == "deep"


async def test_meta_endpoint_reports_providers(client):
    response = await client.get("/api/meta")
    assert response.status_code == 200
    providers = response.json()["providers"]
    assert providers["demo_mode"] is True
    assert providers["llm_provider"] == "demo"
    assert providers["search_provider"] == "demo"
    assert len(response.json()["depths"]) == 3


async def test_repository_agent_blueprints():
    blueprints = repo.agent_blueprints(3)
    roles = [item["role"] for item in blueprints]
    assert roles.count("researcher") == 3
    assert roles[0] == "planner"
    assert roles[-1] == "qa"
    assert len({item["name"] for item in blueprints}) == len(blueprints)
