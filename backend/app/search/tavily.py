"""Tavily search provider."""

from __future__ import annotations

import asyncio
from datetime import date
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.search.base import SearchError, SearchResult


class TavilySearchProvider:
    name = "tavily"
    is_demo = False

    def __init__(self) -> None:
        if not settings.tavily_api_key:
            raise SearchError("TAVILY_API_KEY is not configured")

    async def search(
        self, query: str, *, max_results: int = 5, depth: str = "advanced"
    ) -> list[SearchResult]:
        payload = {
            "api_key": settings.tavily_api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": "advanced" if depth == "deep" else "basic",
            "include_answer": False,
            "include_raw_content": False,
            "include_images": False,
        }
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
                    response = await client.post(settings.tavily_search_url, json=payload)
                if response.status_code in (429, 500, 502, 503, 504):
                    raise SearchError(f"Tavily returned {response.status_code}")
                if response.status_code >= 400:
                    raise SearchError(f"Tavily rejected the request: {response.text[:200]}")
                data = response.json()
                return self._normalise(data.get("results", []))
            except (httpx.HTTPError, SearchError, ValueError) as exc:
                last_error = exc
                if attempt < 2:
                    await asyncio.sleep(1.5 * (attempt + 1))
        raise SearchError(f"Web search failed: {last_error}")

    @staticmethod
    def _normalise(results: list[dict]) -> list[SearchResult]:
        normalised: list[SearchResult] = []
        for item in results:
            url = (item.get("url") or "").strip()
            if not url.startswith(("http://", "https://")):
                continue
            publisher = urlparse(url).netloc.removeprefix("www.")
            normalised.append(
                SearchResult(
                    title=(item.get("title") or url)[:400],
                    url=url,
                    snippet=(item.get("content") or "")[:2000],
                    publisher=publisher,
                    publication_date=item.get("published_date") or None,
                    score=float(item.get("score") or 0.0),
                    text=(item.get("raw_content") or item.get("content") or "")[: settings.max_fetch_chars],
                    meta={"retrieved_on": date.today().isoformat(), "provider": "tavily"},
                )
            )
        return normalised
