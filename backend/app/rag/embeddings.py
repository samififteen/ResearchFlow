"""Embedding providers.

``hashing`` is the default: a deterministic feature-hashing embedder implemented
with numpy so the vector index works with zero heavy dependencies.
``sentence-transformers`` can be enabled with ``EMBEDDING_PROVIDER`` when the
optional package is installed.
"""

from __future__ import annotations

import asyncio
import hashlib
import math
from collections.abc import Sequence

import numpy as np

from app.core.config import settings


class Embedder:
    def __init__(
        self,
        provider: str | None = None,
        model_name: str | None = None,
        dimensions: int | None = None,
    ) -> None:
        self.provider = provider or settings.embedding_provider
        self.model_name = model_name or settings.embedding_model
        self.dimensions = dimensions or settings.embedding_dimensions
        self._model = None

    # -- public API -----------------------------------------------------
    async def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimensions), dtype="float32")
        if self.provider == "sentence-transformers":
            vector = await self._sentence_transformer_embed(list(texts))
            if vector is not None:
                return vector
        return np.stack([self._hash_embed(text) for text in texts]).astype("float32")

    async def embed_query(self, text: str) -> np.ndarray:
        vectors = await self.embed_documents([text])
        return vectors[0] if len(vectors) else np.zeros(self.dimensions, dtype="float32")

    # -- implementations ------------------------------------------------
    async def _sentence_transformer_embed(self, texts: list[str]) -> np.ndarray | None:
        try:
            if self._model is None:
                from sentence_transformers import SentenceTransformer  # type: ignore

                self._model = await asyncio.to_thread(SentenceTransformer, self.model_name)
            return await asyncio.to_thread(
                lambda: self._model.encode(texts, normalize_embeddings=True)  # type: ignore[union-attr]
            )
        except Exception:  # noqa: BLE001 - optional dependency / offline model
            return None

    def _hash_embed(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dimensions, dtype="float32")
        tokens = [token for token in _tokens(text)]
        if not tokens:
            return vector
        for token in tokens:
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        # add bigram signal for a little word-order sensitivity
        for first, second in zip(tokens, tokens[1:], strict=False):
            token = f"{first}_{second}"
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += 0.5 * sign
        norm = float(np.linalg.norm(vector))
        if norm > 0:
            vector /= norm
        return vector


def _tokens(text: str) -> list[str]:
    import re

    return [token for token in re.findall(r"[a-z0-9]{2,}", (text or "").lower())]


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    if a.size == 0 or b.size == 0:
        return 0.0
    denominator = float(np.linalg.norm(a) * np.linalg.norm(b)) or 1.0
    return float(np.dot(a, b) / denominator)


def cosine_isfinite(value: float) -> float:
    return value if math.isfinite(value) else 0.0
