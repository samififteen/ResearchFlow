"""Shared API dependencies: authentication, ownership and rate limiting."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import cache
from app.core.config import settings
from app.core.security import decode_access_token
from app.db.models import ResearchSession, User
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    token = credentials.credentials if credentials else None
    if not token:
        # EventSource cannot set headers, so SSE/WS clients may pass ?token=
        token = request.query_params.get("token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    user = await db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account not found or disabled.")
    request.state.user_id = user.id
    return user


async def get_owned_session(
    session_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> ResearchSession:
    result = await db.execute(
        select(ResearchSession)
        .options(selectinload(ResearchSession.report))
        .where(ResearchSession.id == session_id)
    )
    session = result.scalars().first()
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research session not found.")
    if session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this session.")
    return session


def rate_limit(scope: str, limit: int, window_seconds: int = 60):
    async def dependency(request: Request, user: User = Depends(get_current_user)) -> None:
        key = f"ratelimit:{scope}:{user.id}"
        count = await cache.increment(key, window_seconds)
        if count > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded for {scope}. Try again shortly.",
                headers={"Retry-After": str(window_seconds)},
            )

    return dependency


async def enforce_user_quota(user: User) -> None:
    """Limit how many sessions a user can start per hour."""
    count = await cache.increment(f"ratelimit:research-start:{user.id}", 3600)
    if count > settings.research_rate_limit_per_hour:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Hourly research limit reached. Please wait before starting another session.",
        )
