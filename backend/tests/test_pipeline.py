"""End-to-end multi-agent workflow test (demo providers, deterministic)."""

from __future__ import annotations

import re

import pytest

from tests.helpers import start_session, wait_for_completion

QUESTION = (
    "What does the evidence say about the effect of four-day work weeks on productivity and employee wellbeing?"
)


@pytest.mark.slow
async def test_full_research_pipeline(client, auth):
    session = await start_session(client, auth["headers"], question=QUESTION, depth="quick", agent_count=2)
    session_id = session["id"]

    snapshot = await wait_for_completion(client, auth["headers"], session_id, timeout=150)
    data = snapshot["session"]

    assert data["status"] == "completed", data.get("error")
    assert data["progress"] == 100
    assert data["domain"]
    assert data["plan"]["subtasks"]
    assert data["sources_count"] > 0
    assert data["claims_count"] > 0
    assert data["tokens_used"] >= 0
    assert data["started_at"] and data["completed_at"]

    # ---- agents -------------------------------------------------------
    agents = snapshot["agents"]
    assert all(agent["status"] in {"completed", "requires_review"} for agent in agents), [
        (agent["name"], agent["status"]) for agent in agents
    ]
    roles = {agent["role"]: agent for agent in agents}
    assert roles["planner"]["started_at"] and roles["planner"]["completed_at"]
    assert roles["verifier"]["claims_count"] > 0
    assert roles["writer"]["current_task"]

    # ---- sources are real stored rows and labelled demo ---------------
    sources_response = await client.get(f"/api/research/{session_id}/sources", headers=auth["headers"])
    sources = sources_response.json()["sources"]
    assert len(sources) == data["sources_count"]
    assert all(source["url"].startswith("http") for source in sources)
    assert all(source["retrieval_date"] for source in sources)
    assert all(source["is_demo"] for source in sources), "demo providers must label their data"
    assert all(source["title"].startswith("[DEMO]") for source in sources)

    # ---- claims + verification ----------------------------------------
    claims_response = await client.get(f"/api/research/{session_id}/claims", headers=auth["headers"])
    claims_payload = claims_response.json()
    claims = claims_payload["claims"]
    assert claims
    assert claims_payload["counts"]["verified"] + claims_payload["counts"]["partially_supported"] > 0
    for claim in claims:
        assert claim["status"] in {"verified", "partially_supported", "unsupported", "contradictory"}
        assert claim["source_indexes"], "every claim must cite a retrieved source"
        assert claim["verification"] is not None
        assert claim["verification"]["explanation"]

    # ---- report -------------------------------------------------------
    report_response = await client.get(f"/api/research/{session_id}/report", headers=auth["headers"])
    assert report_response.status_code == 200, report_response.text
    report = report_response.json()
    assert report["title"]
    assert report["executive_summary"]
    assert "## References" in report["content_md"]

    cited = {int(number) for number in re.findall(r"\[(\d{1,3})\]", report["content_md"])}
    assert cited, "report should cite sources"
    assert max(cited) <= len(sources), "citation markers must map to retrieved sources"

    # ---- quality gate + analysis --------------------------------------
    assert data["quality"]["score"] >= 0
    assert isinstance(data["quality"]["checks"], list)
    assert data["analysis"]["limitations"]
    assert "contradictions" in data["analysis"]

    # ---- activity stream history --------------------------------------
    activity = await client.get(f"/api/research/{session_id}/activity", headers=auth["headers"])
    events = activity.json()["activity"]
    types = {event["event_type"] for event in events}
    assert {"session_started", "plan_created", "source_found", "claim_extracted", "session_completed"} <= types
    assert any(event["agent_role"] == "planner" for event in events)

    # ---- tasks ---------------------------------------------------------
    tasks = await client.get(f"/api/research/{session_id}/tasks", headers=auth["headers"])
    assert all(task["status"] == "completed" for task in tasks.json()["tasks"])


@pytest.mark.slow
async def test_stream_replays_snapshot_for_finished_session(client, auth):
    session = await start_session(client, auth["headers"], depth="quick", agent_count=1)
    await wait_for_completion(client, auth["headers"], session["id"])

    async with client.stream(
        "GET", f"/api/research/{session['id']}/stream", headers=auth["headers"]
    ) as response:
        assert response.status_code == 200
        body = b""
        async for chunk in response.aiter_bytes():
            body += chunk
            if b"stream_end" in body:
                break
    text = body.decode()
    assert "session_snapshot" in text
    assert "stream_end" in text


async def test_stream_requires_auth(client, auth):
    session = await start_session(client, auth["headers"], depth="quick", agent_count=1)
    response = await client.get(f"/api/research/{session['id']}/stream")
    assert response.status_code == 401
    await wait_for_completion(client, auth["headers"], session["id"])


async def test_deep_research_creates_iterations(client, auth):
    session = await start_session(
        client,
        auth["headers"],
        question="How are cities adapting building codes for extreme heat?",
        depth="deep",
        agent_count=3,
        time_budget=240,
    )
    snapshot = await wait_for_completion(client, auth["headers"], session["id"], timeout=180)
    assert snapshot["session"]["status"] == "completed"
    # planner + 3 researchers + verifier + critic + writer + qa
    assert len(snapshot["agents"]) == 8
