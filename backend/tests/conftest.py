"""Pytest fixtures.

The suite runs entirely against the deterministic demo providers so it is
fast, offline and reproducible. Live provider behaviour is covered by unit
tests that mock HTTP.
"""

from __future__ import annotations

import os
import pathlib
import sys

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

TEST_DB = BACKEND_ROOT / "test_researchflow.db"
os.environ.update(
    {
        "DATABASE_URL": f"sqlite+aiosqlite:///{TEST_DB.as_posix()}",
        "ENVIRONMENT": "test",
        "DEBUG": "false",
        "SECRET_KEY": "test-secret-key-for-researchflow-ai-suite",
        "FORCE_DEMO_MODE": "true",
        "FETCH_PAGE_CONTENT": "false",
        "EMBEDDING_PROVIDER": "hashing",
        "RATE_LIMIT_PER_MINUTE": "100000",
        "AUTH_RATE_LIMIT_PER_MINUTE": "100000",
        "RESEARCH_RATE_LIMIT_PER_HOUR": "100000",
        "LLM_PROVIDER": "openai",
        "SEARCH_PROVIDER": "tavily",
        "OPENAI_API_KEY": "",
        "TAVILY_API_KEY": "",
        "CACHE_TTL_SECONDS": "1",
    }
)

import httpx  # noqa: E402
import pytest_asyncio  # noqa: E402
from sqlalchemy import delete  # noqa: E402

from app.db.models import (  # noqa: E402
    Agent,
    AgentExecutionLog,
    ClaimVerification,
    ReportVersion,
    ResearchClaim,
    ResearchReport,
    ResearchSession,
    ResearchSource,
    ResearchTask,
    SharedReport,
    User,
    UserSettings,
)
from app.db.session import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402

DELETE_ORDER = [
    ClaimVerification,
    ResearchClaim,
    ResearchSource,
    AgentExecutionLog,
    ResearchTask,
    SharedReport,
    ReportVersion,
    ResearchReport,
    Agent,
    ResearchSession,
    UserSettings,
    User,
]


@pytest_asyncio.fixture(autouse=True)
async def clean_database():
    await init_db()
    async with SessionLocal() as db:
        for model in DELETE_ORDER:
            await db.execute(delete(model))
        await db.commit()
    yield
    from app.services import runner

    for session_id in list(runner._TASKS):
        task = runner._TASKS.get(session_id)
        if task and not task.done():
            task.cancel()


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


@pytest_asyncio.fixture
async def auth(client) -> dict:
    return await register_user(client, "researcher@example.com")


async def register_user(client: httpx.AsyncClient, email: str = "researcher@example.com") -> dict:
    response = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "full_name": "Test Researcher"},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    return {"headers": {"Authorization": f"Bearer {payload['access_token']}"}, "user": payload["user"]}
