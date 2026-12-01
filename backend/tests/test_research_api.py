"""Research API behaviour: lifecycle, ownership, listing and cancellation."""

from __future__ import annotations

from datetime import datetime, timezone

from app.db.models import ResearchSession
from app.db.session import SessionLocal
from app.graph import repository as repo
from tests.conftest import register_user
from tests.helpers import start_session, wait_for_completion


async def test_start_creates_session_and_agents(client, auth):
    session = await start_session(client, auth["headers"], depth="standard", agent_count=3)
    assert session["status"] in {"pending", "planning", "researching"}
    assert session["agent_count"] == 3

    agents = await client.get(f"/api/research/{session['id']}/agents", headers=auth["headers"])
    assert agents.status_code == 200
    roles = [agent["role"] for agent in agents.json()["agents"]]
    assert roles.count("researcher") == 3
    assert {"planner", "verifier", "critic", "writer", "qa"} <= set(roles)

    await wait_for_completion(client, auth["headers"], session["id"])


async def test_validation_rejects_short_question(client, auth):
    response = await client.post(
        "/api/research/start", headers=auth["headers"], json={"question": "too short"}
    )
    assert response.status_code == 422
    assert "question" in response.json()["detail"].lower()


async def test_validation_rejects_bad_depth(client, auth):
    response = await client.post(
        "/api/research/start",
        headers=auth["headers"],
        json={"question": "A perfectly reasonable research question about solar energy?", "depth": "extreme"},
    )
    assert response.status_code == 422


async def test_list_search_and_pagination(client, auth):
    await start_session(client, auth["headers"], question="How does grid-scale battery storage reduce curtailment?")
    await start_session(client, auth["headers"], question="What are the limits of transfer learning in medicine?")
    for session_id in list(__import__("app.services.runner", fromlist=["_TASKS"])._TASKS):
        await wait_for_completion(client, auth["headers"], session_id)

    listing = await client.get("/api/research", headers=auth["headers"])
    assert listing.status_code == 200
    assert listing.json()["total"] == 2

    search = await client.get("/api/research?q=battery", headers=auth["headers"])
    assert search.json()["total"] == 1
    assert "battery" in search.json()["items"][0]["question"].lower()

    page = await client.get("/api/research?page=2&page_size=1", headers=auth["headers"])
    assert page.json()["page"] == 2
    assert len(page.json()["items"]) == 1


async def test_user_cannot_access_other_users_session(client, auth):
    session = await start_session(client, auth["headers"])
    other = await register_user(client, "intruder@example.com")

    assert (await client.get(f"/api/research/{session['id']}", headers=other["headers"])).status_code == 403
    assert (
        await client.get(f"/api/research/{session['id']}/sources", headers=other["headers"])
    ).status_code == 403
    listing = await client.get("/api/research", headers=other["headers"])
    assert listing.json()["total"] == 0

    await wait_for_completion(client, auth["headers"], session["id"])


async def test_cancel_session(client, auth):
    async with SessionLocal() as db:
        user_id = (await client.get("/api/auth/me", headers=auth["headers"])).json()["id"]
        session = ResearchSession(
            user_id=user_id,
            question="Cancellation should leave the session in a cancelled state?",
            depth="standard",
            status="researching",
            stage="researching",
            progress=40,
            agent_count=2,
            time_budget_seconds=300,
            preferred_sources=[],
            config={},
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)
        session_id = session.id

    response = await client.post(f"/api/research/{session_id}/cancel", headers=auth["headers"])
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

    activity = await client.get(f"/api/research/{session_id}/activity", headers=auth["headers"])
    assert any(entry["event_type"] == "session_cancelled" for entry in activity.json()["activity"])


async def test_cancel_completed_session_rejected(client, auth):
    session = await start_session(client, auth["headers"])
    await wait_for_completion(client, auth["headers"], session["id"])
    response = await client.post(f"/api/research/{session['id']}/cancel", headers=auth["headers"])
    assert response.status_code == 400


async def test_resume_unfinished_session(client, auth):
    user_id = (await client.get("/api/auth/me", headers=auth["headers"])).json()["id"]
    async with SessionLocal() as db:
        session = ResearchSession(
            user_id=user_id,
            question="Does resuming a failed session continue the research pipeline correctly?",
            depth="quick",
            status="failed",
            stage="failed",
            progress=30,
            agent_count=2,
            time_budget_seconds=120,
            preferred_sources=[],
            config={},
            error="Interrupted by a server restart.",
            started_at=datetime.now(timezone.utc),
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)
        await repo.create_agents(db, session.id, 2)
        session_id = session.id

    response = await client.post(f"/api/research/{session_id}/resume", headers=auth["headers"])
    assert response.status_code == 200, response.text

    snapshot = await wait_for_completion(client, auth["headers"], session_id)
    assert snapshot["session"]["status"] == "completed"
    assert snapshot["session"]["sources_count"] > 0


async def test_resume_completed_session_rejected(client, auth):
    session = await start_session(client, auth["headers"])
    await wait_for_completion(client, auth["headers"], session["id"])
    response = await client.post(f"/api/research/{session['id']}/resume", headers=auth["headers"])
    assert response.status_code == 400


async def test_delete_session_removes_it(client, auth):
    session = await start_session(client, auth["headers"])
    await wait_for_completion(client, auth["headers"], session["id"])

    deleted = await client.delete(f"/api/research/{session['id']}", headers=auth["headers"])
    assert deleted.status_code == 204
    assert (await client.get(f"/api/research/{session['id']}", headers=auth["headers"])).status_code == 404


async def test_missing_session_returns_404(client, auth):
    response = await client.get("/api/research/not-a-real-id", headers=auth["headers"])
    assert response.status_code == 404
