"""Attribution / provenance helpers.

Every claim or citation the UI renders is traced back to a stored
``research_sources`` row. These helpers keep that mapping consistent.
"""

from __future__ import annotations

import re

CITATION_PATTERN = re.compile(r"\[(\d{1,3})\]")


def source_label(index: int) -> str:
    return f"[{index}]"


def number_sources(sources: list[dict]) -> dict[str, int]:
    """Map source id -> 1-based citation index (stable by retrieval order)."""
    return {source["id"]: index for index, source in enumerate(sources, start=1)}


def extract_citation_numbers(text: str) -> set[int]:
    return {int(match) for match in CITATION_PATTERN.findall(text or "")}


def strip_demo_prefix(title: str) -> str:
    return title.replace("[DEMO] ", "")
