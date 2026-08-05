from __future__ import annotations

import re
from collections.abc import Sequence

from rank_bm25 import BM25Okapi

from .models import Chunk, RetrievalResult


TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")


def tokenize(text: str) -> list[str]:
    """Normalize text into lowercase BM25 terms."""
    return [
        match.group(0).lower()
        for match in TOKEN_RE.finditer(text)
    ]


class BM25Store:
    """In-memory keyword index backed by rank-bm25."""

    def __init__(
        self,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.k1 = k1
        self.b = b

        self._chunks: list[Chunk] = []
        self._index: BM25Okapi | None = None

    def index(self, chunks: Sequence[Chunk]) -> None:
        self._chunks = list(chunks)

        if not self._chunks:
            self._index = None
            return

        tokenized_corpus = [
            tokenize(chunk.text)
            for chunk in self._chunks
        ]

        self._index = BM25Okapi(
            tokenized_corpus,
            k1=self.k1,
            b=self.b,
        )

    def search(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[RetrievalResult]:
        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")

        if self._index is None:
            return []

        query_terms = tokenize(query)

        if not query_terms:
            return []

        scores = self._index.get_scores(query_terms)

        ranked_indices = sorted(
            range(len(self._chunks)),
            key=lambda index: float(scores[index]),
            reverse=True,
        )

        results: list[RetrievalResult] = []

        for index in ranked_indices:
            score = float(scores[index])

            if score <= 0:
                continue

            results.append(
                RetrievalResult(
                    chunk=self._chunks[index],
                    score=score,
                )
            )

            if len(results) >= top_k:
                break

        return results