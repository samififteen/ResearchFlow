"""Demo search provider.

Returns clearly labelled sample material. Every result carries ``is_demo=True``
and a ``[DEMO]`` title prefix, and the UI shows a demo banner for any session
that used them, so sample content can never be mistaken for live research.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.agents import text_utils as tu
from app.search.base import SearchResult

DEMO_PUBLISHERS = [
    ("Demo Research Digest", "demo-research.example.org", 0),
    ("Open Evidence Review (sample)", "open-evidence.example.org", 1),
    ("Applied Policy Brief (sample)", "policy-brief.example.org", 2),
    ("Practitioner Survey Archive (sample)", "survey-archive.example.org", 3),
]

BODY_TEMPLATES = [
    (
        "Background",
        "{topic} has been studied as a distinct research area for roughly a decade. Early work "
        "focused on definitions and measurement, while recent work concentrates on outcomes and "
        "implementation. Reviewers repeatedly note that {topic} is difficult to compare across "
        "studies because the underlying definitions differ.",
    ),
    (
        "Quantitative evidence",
        "Across the sampled literature on {topic}, adoption estimates range from 38% to 52% of "
        "eligible organisations, depending on how adoption is defined. Studies that required "
        "sustained use for twelve months reported lower figures than studies that counted any "
        "trial. Reported effect sizes cluster between a 9% and 14% improvement on the measured "
        "outcome.",
    ),
    (
        "Mechanisms",
        "Three mechanisms are proposed for the effects attributed to {topic}: reductions in "
        "coordination cost, faster feedback loops, and better targeting of limited resources. The "
        "evidence for the coordination mechanism is the most consistent, appearing in four of the "
        "reviewed studies.",
    ),
    (
        "Challenges",
        "Implementation barriers for {topic} include skills shortages, unclear ownership and the "
        "difficulty of measuring outcomes that appear only after long delays. Several authors warn "
        "that early positive results often fail to persist once the initial programme support ends.",
    ),
    (
        "Competing views",
        "One body of work argues that the benefits of {topic} are overstated because studies "
        "select unusually well-resourced settings. A second body of work counters that the "
        "constraint is measurement rather than effect, and that under-reporting hides real gains.",
    ),
    (
        "Outlook",
        "Forecasts for {topic} generally project continued growth, though confidence in the "
        "projections is low because most estimates extrapolate from a small number of early "
        "adopters. Researchers consistently call for longitudinal designs and shared measurement "
        "standards.",
    ),
]


def _topic_from(query: str) -> str:
    words = [w for w in tu.content_tokens(query) if len(w) > 3]
    return " ".join(words[:4]) or "the research topic"


class DemoSearchProvider:
    name = "demo"
    is_demo = True

    async def search(
        self, query: str, *, max_results: int = 5, depth: str = "advanced"
    ) -> list[SearchResult]:
        topic = _topic_from(query)
        # Deterministic but query-dependent ordering so different subtasks see
        # different slices of the sample corpus.
        seed = sum(ord(char) for char in query) % len(BODY_TEMPLATES)
        rotation = BODY_TEMPLATES[seed:] + BODY_TEMPLATES[:seed]
        count = max(2, min(max_results, 4))
        results: list[SearchResult] = []

        for index in range(count):
            publisher, domain, offset = DEMO_PUBLISHERS[index % len(DEMO_PUBLISHERS)]
            sections = [rotation[index % len(rotation)], rotation[(index + 2) % len(rotation)]]
            text = "\n\n".join(
                f"{heading}. {body.format(topic=topic)}" for heading, body in sections
            )
            slug = tu.titlecase_slug(f"{topic}-{index + 1}")
            published = (date(2024, 3, 1) + timedelta(days=offset * 120)).isoformat()
            results.append(
                SearchResult(
                    title=f"[DEMO] {sections[0][0]} of {topic} — sample source {index + 1}",
                    url=f"https://{domain}/{slug}",
                    snippet=tu.truncate(sections[0][1].format(topic=topic), 320),
                    publisher=publisher,
                    publication_date=published,
                    score=round(0.9 - index * 0.11, 2),
                    text=text[: settings_limit()],
                    is_demo=True,
                    meta={"retrieved_on": date.today().isoformat(), "provider": "demo"},
                )
            )
        return results


def settings_limit() -> int:
    from app.core.config import settings

    return settings.max_fetch_chars
