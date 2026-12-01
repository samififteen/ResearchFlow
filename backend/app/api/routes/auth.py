"""Authentication routes."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.api.serializers import iso
from app.core.cache import cache
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User, UserSettings
from app.db.session import get_db
from app.schemas import (
    AccountUpdate,
    ApiMessage,
    ForgotPasswordRequest,
    PasswordChange,
    ResetPasswordRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


async def _client_rate_limit(request: Request, scope: str, limit: int) -> None:
    client = request.client.host if request.client else "unknown"
    count = await cache.increment(f"ratelimit:{scope}:{client}", 60)
    if count > limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please wait a minute and try again.",
        )


def _user_out(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "is_active": user.is_active,
        "created_at": iso(user.created_at),
    }


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: UserCreate, request: Request, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    await _client_rate_limit(request, "register", settings.auth_rate_limit_per_minute)
    email = payload.email.lower().strip()
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalars().first() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(email=email, full_name=payload.full_name.strip(), hashed_password=hash_password(payload.password))
    db.add(user)
    await db.commit()
    await db.refresh(user)

    db.add(
        UserSettings(
            user_id=user.id,
            llm_provider="openai" if settings.llm_configured else "mock",
            llm_model=settings.llm_model if settings.llm_configured else "demo-heuristic-v1",
            default_depth="standard",
            default_agent_count=3,
            default_time_budget=300,
            preferred_sources=[],
        )
    )
    await db.commit()

    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=UserOut(**_user_out(user)))


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, request: Request, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    await _client_rate_limit(request, "login", settings.auth_rate_limit_per_minute)
    result = await db.execute(select(User).where(User.email == payload.email.lower().strip()))
    user = result.scalars().first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is disabled.")
    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()
    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=UserOut(**_user_out(user)))


@router.post("/logout", response_model=ApiMessage)
async def logout(user: User = Depends(get_current_user)) -> ApiMessage:
    # Tokens are stateless; the client discards the credential. Exposed so the
    # UI can clear server-side caches tied to the account in future.
    return ApiMessage(message="Signed out.")


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(**_user_out(user))


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: AccountUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> UserOut:
    user.full_name = payload.full_name.strip()
    await db.commit()
    return UserOut(**_user_out(user))


@router.post("/password", response_model=ApiMessage)
async def change_password(
    payload: PasswordChange, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> ApiMessage:
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    user.hashed_password = hash_password(payload.new_password)
    await db.commit()
    return ApiMessage(message="Password updated.")


@router.post("/forgot-password", response_model=ApiMessage)
async def forgot_password(
    payload: ForgotPasswordRequest, request: Request, db: AsyncSession = Depends(get_db)
) -> ApiMessage:
    await _client_rate_limit(request, "forgot", 10)
    result = await db.execute(select(User).where(User.email == payload.email.lower().strip()))
    user = result.scalars().first()
    message = "If an account exists for that email, a password reset link has been created."
    if user is None:
        return ApiMessage(message=message)

    token = secrets.token_urlsafe(32)
    await cache.set_json(f"password-reset:{token}", {"user_id": user.id}, ttl=1800)
    detail = None
    if settings.environment != "production":
        # Only exposed locally so the reset flow is testable without an email provider.
        detail = {"reset_token": token, "note": "Development only: no email provider is configured."}
    return ApiMessage(message=message, detail=detail)


@router.post("/reset-password", response_model=ApiMessage)
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)) -> ApiMessage:
    record = await cache.get_json(f"password-reset:{payload.token}")
    if not record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This reset link is invalid or has expired.")
    user = await db.get(User, record.get("user_id"))
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account not found.")
    user.hashed_password = hash_password(payload.password)
    await db.commit()
    return ApiMessage(message="Password reset. You can sign in with the new password.")
