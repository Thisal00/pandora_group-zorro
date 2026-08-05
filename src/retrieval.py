from __future__ import annotations

from .bm25_store import BM25Store
from .models import Chunk, RetrievalResult
from .vector_store import InMemoryVectorStore


class HybridRetriever:
    def __init__(self) -> None:
        self._bm25 = BM25Store()
        self._vectors = InMemoryVectorStore()

    def index(self, chunks: list[Chunk]) -> None:
        self._bm25.index(chunks)
        self._vectors.index(chunks)

    def search(self, query: str, top_k: int = 5) -> list[RetrievalResult]:
        merged: dict[str, RetrievalResult] = {}
        for weight, results in ((0.55, self._bm25.search(query, top_k * 2)), (0.45, self._vectors.search(query, top_k * 2))):
            for result in results:
                existing = merged.get(result.chunk.id)
                score = result.score * weight
                if existing:
                    merged[result.chunk.id] = RetrievalResult(result.chunk, existing.score + score)
                else:
                    merged[result.chunk.id] = RetrievalResult(result.chunk, score)
        return sorted(merged.values(), key=lambda item: item.score, reverse=True)[:top_k]

