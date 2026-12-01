"""Search provider factory."""

from __future__ import annotations

from app.core.config import settings
from app.search.base import SearchProvider
from app.search.mock import DemoSearchProvider


def get_search_provider() -> SearchProvider:
    if settings.search_configured:
        from app.search.tavily import TavilySearchProvider

        return TavilySearchProvider()
    return DemoSearchProvider()
