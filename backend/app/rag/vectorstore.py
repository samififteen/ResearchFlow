"""In-process vector index used for passage retrieval and de-duplication."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from app.rag.embeddings import Embedder


@dataclass
class VectorRecord:
    id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    vector: np.ndarray | None = None


class VectorIndex:
    """Cosine-similarity index.

    Kept intentionally small (one index per research session) so the pipeline
    needs no external vector database, while still performing real semantic
    retrieval over embedded passages.
    """

    def __init__(self, embedder: Embedder | None = None) -> None:
        self.embedder = embedder or Embedder()
        self._records: list[VectorRecord] = []
        self._matrix: np.ndarray | None = None

    def __len__(self) -> int:
        return len(self._records)

    async def add_many(self, items: Sequence[tuple[str, str, dict[str, Any]]]) -> None:
        if not items:
            return
        vectors = await self.embedder.embed_documents([text for _, text, _ in items])
        for (record_id, text, metadata), vector in zip(items, vectors, strict=False):
            if any(record.id == record_id for record in self._records):
                continue
            self._records.append(VectorRecord(id=record_id, text=text, metadata=metadata, vector=vector))
        self._matrix = None

    async def search(self, query: str, k: int = 4, min_score: float = 0.0) -> list[tuple[VectorRecord, float]]:
        if not self._records:
            return []
        if self._matrix is None:
            self._matrix = np.stack([record.vector for record in self._records if record.vector is not None])
        query_vector = await self.embedder.embed_query(query)
        scores = self._matrix @ query_vector
        ranked = np.argsort(-scores)[: max(1, k)]
        return [
            (self._records[int(index)], float(scores[int(index)]))
            for index in ranked
            if float(scores[int(index)]) >= min_score
        ]

    async def duplicate_of(self, text: str, threshold: float = 0.93) -> str | None:
        matches = await self.search(text, k=1)
        if matches and matches[0][1] >= threshold:
            return matches[0][0].id
        return None
