"""Small, dependency-free text utilities shared by the agents."""

from __future__ import annotations

import re

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "than", "that", "this", "these", "those",
    "is", "are", "was", "were", "be", "been", "being", "to", "of", "in", "on", "for", "with", "as",
    "by", "at", "from", "it", "its", "we", "you", "they", "he", "she", "i", "not", "no", "do",
    "does", "did", "can", "could", "should", "would", "will", "may", "might", "must", "have",
    "has", "had", "about", "into", "over", "under", "between", "how", "what", "why", "when",
    "where", "which", "who", "vs", "versus", "more", "most", "some", "any", "all",
}

WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'\-]{1,}")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def tokenize(text: str) -> list[str]:
    return [w.lower() for w in WORD_RE.findall(text or "")]


def content_tokens(text: str) -> list[str]:
    return [w for w in tokenize(text) if w not in STOPWORDS and len(w) > 2]


def keywords_from(text: str, limit: int = 8) -> list[str]:
    counts: dict[str, int] = {}
    for token in content_tokens(text):
        counts[token] = counts.get(token, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [word for word, _ in ordered[:limit]]


def sentences(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", (text or "").replace("\n", " ")).strip()
    if not cleaned:
        return []
    parts = [part.strip() for part in SENTENCE_RE.split(cleaned)]
    return [part for part in parts if len(part.split()) >= 6][:60]


def overlap_ratio(a: str, b: str) -> float:
    """Share of content tokens of ``a`` that also appear in ``b``."""
    left = set(content_tokens(a))
    if not left:
        return 0.0
    right = set(content_tokens(b))
    return len(left & right) / len(left)


def jaccard(a: str, b: str) -> float:
    left, right = set(content_tokens(a)), set(content_tokens(b))
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?\s?(?:%|percent|million|billion|bn|m|k|years?|x)?", re.I)
NEGATIONS = ("not ", "no ", "never ", "without ", "unlikely", "isn't", "aren't", "doesn't", "fails")


def numbers_in(text: str) -> list[str]:
    return [match.group(0).lower().replace(" ", "") for match in NUMBER_RE.finditer(text or "")]


def has_negation(text: str) -> bool:
    low = (text or "").lower()
    return any(neg in low for neg in NEGATIONS)


def titlecase_slug(text: str, limit: int = 60) -> str:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())[:8]
    return "-".join(words)[:limit].strip("-") or "topic"


def truncate(text: str, limit: int) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def sentence_case(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return text
    return text[0].upper() + text[1:]


def dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out
