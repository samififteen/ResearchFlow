"""User settings and provider metadata."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.api.serializers import iso
from app.core.config import settings as app_settings
from app.db.models import User, UserSettings
from app.db.session import get_db
from app.schemas import SettingsUpdate

router = APIRouter(tags=["settings"])

MODEL_CATALOGUE = [
    "gpt-4o-mini",
    "gpt-4o",
    "gpt-4.1-mini",
    "o4-mini",
]


def provider_status() -> dict:
    return {
        "llm_provider": app_settings.llm_provider if app_settings.llm_configured else "demo",
        "llm_configured": app_settings.llm_configured,
        "llm_model": app_settings.llm_model if app_settings.llm_configured else "demo-heuristic-v1",
        "search_provider": app_settings.search_provider if app_settings.search_configured else "demo",
        "search_configured": app_settings.search_configured,
        "embedding_provider": app_settings.embedding_provider,
        "demo_mode": app_settings.demo_mode,
        "max_agents": app_settings.max_agents,
        "models": MODEL_CATALOGUE,
    }


async def _get_or_create(db: AsyncSession, user_id: str) -> UserSettings:
    row = (
        await db.execute(select(UserSettings).where(UserSettings.user_id == user_id))
    ).scalars().first()
    if row is None:
        row = UserSettings(user_id=user_id)
        db.add(row)
        await db.commit()
        await db.refresh(row)
    return row


def _serialise(row: UserSettings) -> dict:
    return {
        "llm_provider": row.llm_provider,
        "llm_model": row.llm_model,
        "temperature": row.temperature,
        "default_depth": row.default_depth,
        "default_agent_count": row.default_agent_count,
        "default_time_budget": row.default_time_budget,
        "preferred_sources": row.preferred_sources or [],
        "language": row.language,
        "auto_verify": row.auto_verify,
        "updated_at": iso(row.updated_at),
    }


@router.get("/meta")
async def meta() -> dict:
    return {
        "app_name": app_settings.app_name,
        "environment": app_settings.environment,
        "providers": provider_status(),
        "depths": [
            {"key": "quick", "label": "Quick research", "agents": 2, "eta": "~1 min", "description": "2 agents, fewer sources, no revision loop."},
            {"key": "standard", "label": "Standard research", "agents": 3, "eta": "~2 min", "description": "3 agents, verification and one QA revision."},
            {"key": "deep", "label": "Deep research", "agents": 4, "eta": "~4 min", "description": "4 agents, follow-up research rounds and two QA revisions."},
        ],
    }


@router.get("/settings")
async def get_settings(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    row = await _get_or_create(db, user.id)
    return {"settings": _serialise(row), "providers": provider_status()}


@router.put("/settings")
async def update_settings(
    payload: SettingsUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = await _get_or_create(db, user.id)
    data = payload.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in data.items():
        setattr(row, field, value)
    await db.commit()
    await db.refresh(row)
    return {"settings": _serialise(row), "providers": provider_status()}
