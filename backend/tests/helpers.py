"""Test helpers for driving the async research pipeline."""

from __future__ import annotations

import asyncio

import httpx

TERMINAL = {"completed", "failed", "cancelled"}


async def start_session(
    client: httpx.AsyncClient,
    headers: dict,
    question: str = "How effective are retrieval-augmented generation systems at reducing hallucination in production?",
    depth: str = "quick",
    agent_count: int = 2,
    time_budget: int = 120,
) -> dict:
    response = await client.post(
        "/api/research/start",
        headers=headers,
        json={
            "question": question,
            "depth": depth,
            "agent_count": agent_count,
            "preferred_sources": ["Peer-reviewed papers", "Documentation"],
            "time_budget_seconds": time_budget,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def wait_for_completion(
    client: httpx.AsyncClient, headers: dict, session_id: str, timeout: float = 90.0
) -> dict:
    deadline = asyncio.get_event_loop().time() + timeout
    snapshot: dict = {}
    while asyncio.get_event_loop().time() < deadline:
        response = await client.get(f"/api/research/{session_id}", headers=headers)
        assert response.status_code == 200, response.text
        snapshot = response.json()
        if snapshot["session"]["status"] in TERMINAL:
            return snapshot
        await asyncio.sleep(0.35)
    raise AssertionError(f"Session did not finish in time: {snapshot.get('session', {}).get('status')}")
