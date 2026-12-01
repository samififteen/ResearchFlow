"""Search provider contract."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    publisher: str = ""
    publication_date: str | None = None
    score: float = 0.0
    text: str = ""
    is_demo: bool = False
    meta: dict = field(default_factory=dict)


class SearchProvider(Protocol):
    name: str
    is_demo: bool

    async def search(self, query: str, *, max_results: int = 5, depth: str = "advanced") -> list[SearchResult]: ...


class SearchError(RuntimeError):
    """Raised when a provider fails in a way the caller should log and skip."""
