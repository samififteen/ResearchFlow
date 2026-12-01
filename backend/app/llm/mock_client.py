"""Demo LLM client.

Produces structured agent output from real retrieved snippets (or the labelled
demo corpus) using deterministic heuristics. No network access, no fabricated
sources: the engine only rewrites and scores text that exists in the pipeline
state.
"""

from __future__ import annotations

from typing import Any

from app.agents.demo_engine import run_demo_role
from app.llm.base import LLMResponse


class MockLLMClient:
    provider = "demo"
    model = "demo-heuristic-v1"
    is_demo = True

    def __init__(self, model: str | None = None) -> None:
        self.model = model or "demo-heuristic-v1"

    async def complete_json(
        self,
        *,
        role: str,
        system: str,
        user: str,
        context: dict[str, Any] | None = None,
        **_: Any,
    ) -> LLMResponse:
        data = run_demo_role(role, context or {})
        return LLMResponse(
            data=data,
            text="",
            model=self.model,
            provider=self.provider,
            fallback_used=True,
            meta={"role": role, "mode": "demo"},
        )
