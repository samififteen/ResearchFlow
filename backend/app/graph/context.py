"""Per-session runtime shared by the LangGraph nodes."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings
from app.llm.base import LLMClient
from app.rag.vectorstore import VectorIndex
from app.search.base import SearchProvider


class ResearchCancelled(Exception):
    """Raised when the user cancels a session."""


class BudgetExceeded(Exception):
    """Raised internally when the research time budget is exhausted."""


@dataclass
class PipelineRuntime:
    session_id: str
    user_id: str
    llm: LLMClient
    search: SearchProvider
    demo_mode: bool
    agent_count: int
    time_budget_seconds: int
    preferred_sources: list[str] = field(default_factory=list)
    started_monotonic: float = field(default_factory=time.monotonic)
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    db_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    index: VectorIndex = field(default_factory=VectorIndex)
    tokens: int = 0
    errors: list[str] = field(default_factory=list)
    fallback_steps: list[str] = field(default_factory=list)
    task_handle: asyncio.Task | None = None

    @property
    def deadline(self) -> float:
        soft = self.started_monotonic + self.time_budget_seconds
        hard = self.started_monotonic + settings.session_hard_timeout_seconds
        return min(soft, hard)

    def time_left(self) -> float:
        return self.deadline - time.monotonic()

    def check(self) -> None:
        if self.cancel_event.is_set():
            raise ResearchCancelled()
        if self.time_left() <= 0:
            raise BudgetExceeded()

    def budget_ok(self, minimum_seconds: float = 5.0) -> bool:
        return self.time_left() > minimum_seconds

    def add_tokens(self, count: int) -> None:
        self.tokens += max(0, int(count or 0))

    def note_error(self, message: str) -> None:
        self.errors.append(message)
        # keep memory bounded
        del self.errors[:-20]


_RUNTIMES: dict[str, PipelineRuntime] = {}


def register_runtime(runtime: PipelineRuntime) -> PipelineRuntime:
    _RUNTIMES[runtime.session_id] = runtime
    return runtime


def get_runtime(session_id: str) -> PipelineRuntime:
    runtime = _RUNTIMES.get(session_id)
    if runtime is None:
        raise RuntimeError(f"No active pipeline runtime for session {session_id}")
    return runtime


def runtime_exists(session_id: str) -> bool:
    return session_id in _RUNTIMES


def unregister_runtime(session_id: str) -> None:
    _RUNTIMES.pop(session_id, None)


def active_session_ids() -> list[str]:
    return list(_RUNTIMES)


def runtime_snapshot(session_id: str) -> dict[str, Any] | None:
    runtime = _RUNTIMES.get(session_id)
    if runtime is None:
        return None
    return {
        "demo_mode": runtime.demo_mode,
        "tokens": runtime.tokens,
        "time_left": round(runtime.time_left(), 1),
    }
