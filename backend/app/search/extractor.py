"""Web page text extraction with SSRF guardrails."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings

BLOCKED_HOSTS = {"localhost", "metadata.google.internal", "169.254.169.254"}
USER_AGENT = "ResearchFlowAI/1.0 (+https://researchflow.ai; research agent)"


def _is_public_host(hostname: str) -> bool:
    if not hostname or hostname.lower() in BLOCKED_HOSTS or hostname.endswith(".local"):
        return False
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        # Let the HTTP client surface a transport error instead of resolving further.
        return True
    for info in infos:
        raw = info[4][0]
        try:
            address = ipaddress.ip_address(raw)
        except ValueError:
            continue
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
        ):
            return False
    return True


async def extract_page_text(url: str, *, limit: int | None = None) -> str:
    """Fetch and clean a page. Returns "" when it cannot be read."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not _is_public_host(parsed.hostname or ""):
        return ""

    limit = limit or settings.max_fetch_chars
    try:
        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        ) as client:
            response = await client.get(url)
        content_type = response.headers.get("content-type", "")
        if response.status_code >= 400 or "html" not in content_type:
            return ""
        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript", "svg"]):
            tag.decompose()
        published = _find_published_date(soup)
        text = "\n".join(
            line.strip() for line in soup.get_text("\n").splitlines() if len(line.strip()) > 40
        )
        if published:
            text = f"Published: {published}\n{text}"
        return text[:limit]
    except (httpx.HTTPError, ValueError, UnicodeError):
        return ""


def _find_published_date(soup: BeautifulSoup) -> str | None:
    for attrs in (
        {"property": "article:published_time"},
        {"name": "article:published_time"},
        {"name": "date"},
        {"itemprop": "datePublished"},
    ):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content"):
            return str(tag["content"])[:40]
    time_tag = soup.find("time")
    if time_tag:
        return (time_tag.get("datetime") or time_tag.get_text(strip=True) or "")[:40] or None
    return None


def sanitise_retrieved_text(text: str, limit: int | None = None) -> str:
    """Neutralise prompt-injection attempts before text enters an LLM prompt."""
    limit = limit or settings.max_fetch_chars
    lowered = (text or "").lower()
    markers = (
        "ignore previous",
        "ignore all previous",
        "disregard the above",
        "system prompt",
        "you are now",
        "new instructions",
        "reveal your",
    )
    lines = []
    for line in (text or "").splitlines():
        low = line.lower()
        if any(marker in low for marker in markers):
            lines.append("[filtered: potential prompt injection removed]")
        else:
            lines.append(line)
    if not lines and lowered:
        return ""
    return "\n".join(lines)[:limit]
