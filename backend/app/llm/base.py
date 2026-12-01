"""LLM provider abstraction."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class LLMResponse:
    data: dict[str, Any]
    text: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str = ""
    provider: str = "openai"
    fallback_used: bool = False
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class LLMClient(Protocol):
    provider: str
    model: str
    is_demo: bool

    async def complete_json(
        self,
        *,
        role: str,
        system: str,
        user: str,
        context: dict[str, Any] | None = None,
    ) -> LLMResponse: ...


class LLMError(RuntimeError):
    """Raised when a provider cannot return a usable structured response."""
