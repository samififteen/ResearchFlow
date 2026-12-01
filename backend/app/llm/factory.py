"""LLM provider factory."""

from __future__ import annotations

from app.core.config import settings
from app.llm.base import LLMClient
from app.llm.mock_client import MockLLMClient


def get_llm_client(model_override: str | None = None) -> LLMClient:
    """Return a live client when an API key exists, otherwise the demo client.

    The demo client is deterministic and only ever consumes data that was
    actually retrieved (or the labelled demo fixtures), so the pipeline behaves
    the same way in both modes.
    """
    if settings.llm_configured:
        from app.llm.openai_client import OpenAICompatibleClient

        return OpenAICompatibleClient(model=model_override or settings.llm_model)
    return MockLLMClient(model="demo-heuristic-v1")
