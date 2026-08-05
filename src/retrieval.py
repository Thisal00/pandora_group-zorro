from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .bm25_store import BM25Store
from .models import Chunk, RetrievalResult
from .vector_store import InMemoryVectorStore


DEFAULT_RRF_K = 60
DEFAULT_CANDIDATE_MULTIPLIER = 3


class MutableSearchIndex(Protocol):
    """Common interface for BM25 and vector indexes."""

    def index(self, chunks: Sequence[Chunk]) -> None:
        ...

    def search(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[RetrievalResult]:
        ...


def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[RetrievalResult]],
    top_k: int = 5,
    rrf_k: int = DEFAULT_RRF_K,
) -> list[RetrievalResult]:
    """
    Combine rankings using Reciprocal Rank Fusion.

    Raw BM25 and vector scores are not combined because they use
    different scales. Only each chunk's position in each ranking matters.
    """
    if top_k <= 0:
        raise ValueError("top_k must be greater than zero")

    if rrf_k <= 0:
        raise ValueError("rrf_k must be greater than zero")

    fused_scores: dict[str, float] = {}
    chunks_by_id: dict[str, Chunk] = {}

    for ranked_results in ranked_lists:
        seen_in_list: set[str] = set()

        for rank, result in enumerate(
            ranked_results,
            start=1,
        ):
            chunk_id = result.chunk.id

            # Prevent one retriever from contributing twice for the
            # same chunk.
            if chunk_id in seen_in_list:
                continue

            seen_in_list.add(chunk_id)
            chunks_by_id.setdefault(
                chunk_id,
                result.chunk,
            )

            contribution = 1.0 / (rrf_k + rank)

            fused_scores[chunk_id] = (
                fused_scores.get(chunk_id, 0.0)
                + contribution
            )

    if not fused_scores:
        return []

    ordered_results = sorted(
        fused_scores.items(),
        key=lambda item: (-item[1], item[0]),
    )[:top_k]

    # Normalize scores for display while retaining the RRF order.
    highest_score = ordered_results[0][1]

    return [
        RetrievalResult(
            chunk=chunks_by_id[chunk_id],
            score=raw_score / highest_score,
        )
        for chunk_id, raw_score in ordered_results
    ]


class HybridRetriever:
    """Combine BM25 and vector search using RRF."""

    def __init__(
        self,
        bm25_store: MutableSearchIndex | None = None,
        vector_store: MutableSearchIndex | None = None,
        rrf_k: int = DEFAULT_RRF_K,
        candidate_multiplier: int = (
            DEFAULT_CANDIDATE_MULTIPLIER
        ),
    ) -> None:
        if rrf_k <= 0:
            raise ValueError(
                "rrf_k must be greater than zero"
            )

        if candidate_multiplier <= 0:
            raise ValueError(
                "candidate_multiplier must be greater than zero"
            )

        # The lightweight in-memory vector store keeps unit tests fast.
        # The real application injects ChromaVectorStore.
        self._bm25 = bm25_store or BM25Store()
        self._vectors = (
            vector_store or InMemoryVectorStore()
        )

        self.rrf_k = rrf_k
        self.candidate_multiplier = candidate_multiplier

    def index(self, chunks: Sequence[Chunk]) -> None:
        chunk_list = list(chunks)

        self._bm25.index(chunk_list)
        self._vectors.index(chunk_list)

    def search(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[RetrievalResult]:
        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError(
                "top_k must be greater than zero"
            )

        candidate_count = (
            top_k * self.candidate_multiplier
        )

        bm25_results = self._bm25.search(
            query,
            candidate_count,
        )

        vector_results = self._vectors.search(
            query,
            candidate_count,
        )

        return reciprocal_rank_fusion(
            [bm25_results, vector_results],
            top_k=top_k,
            rrf_k=self.rrf_k,
        )