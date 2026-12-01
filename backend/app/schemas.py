"""Pydantic request/response schemas."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

DepthLiteral = Literal["quick", "standard", "deep"]


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=160)

    @field_validator("password")
    @classmethod
    def _strong_enough(cls, value: str) -> str:
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("Password must contain at least one letter and one number.")
        return value


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    is_active: bool
    created_at: Any | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=128)


class ResearchStartRequest(BaseModel):
    question: str = Field(min_length=10, max_length=2000)
    depth: DepthLiteral = "standard"
    agent_count: int = Field(default=3, ge=1, le=6)
    preferred_sources: list[str] = Field(default_factory=list, max_length=8)
    time_budget_seconds: int = Field(default=300, ge=60, le=900)
    llm_model: str | None = Field(default=None, max_length=80)

    @field_validator("question")
    @classmethod
    def _strip_question(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Please describe the research question in at least 10 characters.")
        return value

    @field_validator("preferred_sources")
    @classmethod
    def _clean_sources(cls, value: list[str]) -> list[str]:
        cleaned = []
        for item in value:
            item = str(item).strip()[:80]
            if item and item not in cleaned:
                cleaned.append(item)
        return cleaned[:8]


class ResearchListItem(BaseModel):
    id: str
    question: str
    domain: str | None = None
    depth: str
    status: str
    stage: str | None = None
    progress: int
    sources_count: int
    claims_count: int
    demo_mode: bool
    created_at: Any | None = None
    completed_at: Any | None = None
    report_id: str | None = None
    report_title: str | None = None
    quality_score: int | None = None


class PaginatedSessions(BaseModel):
    items: list[ResearchListItem]
    total: int
    page: int
    page_size: int


class ReportUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    content_md: str | None = Field(default=None, max_length=200_000)
    executive_summary: str | None = Field(default=None, max_length=8000)
    change_note: str | None = Field(default=None, max_length=240)


class RegenerateRequest(BaseModel):
    section: str | None = Field(default=None, max_length=120)
    instructions: str | None = Field(default=None, max_length=1000)


class SettingsUpdate(BaseModel):
    llm_provider: Literal["openai", "mock"] | None = None
    llm_model: str | None = Field(default=None, max_length=80)
    temperature: float | None = Field(default=None, ge=0.0, le=1.5)
    default_depth: DepthLiteral | None = None
    default_agent_count: int | None = Field(default=None, ge=1, le=6)
    default_time_budget: int | None = Field(default=None, ge=60, le=900)
    preferred_sources: list[str] | None = Field(default=None, max_length=8)
    language: str | None = Field(default=None, max_length=16)
    auto_verify: bool | None = None


class AccountUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=160)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class ShareCreateRequest(BaseModel):
    access: Literal["link", "private"] = "link"
    expires_in_days: int | None = Field(default=None, ge=1, le=365)


class ShareOut(BaseModel):
    id: str
    token: str
    access: str
    url: str
    view_count: int
    created_at: Any | None = None
    expires_at: Any | None = None


class ApiMessage(BaseModel):
    message: str
    detail: dict[str, Any] | None = None
