from __future__ import annotations

import math
from collections import Counter

from .bm25_store import tokenize
from .models import Chunk, RetrievalResult


def cosine_similarity(left: Counter[str], right: Counter[str]) -> float:
    overlap = set(left) & set(right)
    numerator = sum(left[token] * right[token] for token in overlap)
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


class InMemoryVectorStore:
    """Small deterministic vector store for tests and local demos."""

    def __init__(self) -> None:
        self._chunks: list[Chunk] = []
        self._vectors: list[Counter[str]] = []

    def index(self, chunks: list[Chunk]) -> None:
        self._chunks = chunks
        self._vectors = [Counter(tokenize(chunk.text)) for chunk in chunks]

    def search(self, query: str, top_k: int = 5) -> list[RetrievalResult]:
        query_vector = Counter(tokenize(query))
        results = [
            RetrievalResult(chunk=chunk, score=cosine_similarity(vector, query_vector))
            for chunk, vector in zip(self._chunks, self._vectors, strict=True)
        ]
        return [result for result in sorted(results, key=lambda item: item.score, reverse=True)[:top_k] if result.score > 0]

