from __future__ import annotations

import math
import re
from collections import Counter

from .models import Chunk, RetrievalResult


TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_RE.finditer(text)]


class BM25Store:
    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._chunks: list[Chunk] = []
        self._term_counts: list[Counter[str]] = []
        self._doc_freq: Counter[str] = Counter()
        self._avgdl = 0.0

    def index(self, chunks: list[Chunk]) -> None:
        self._chunks = chunks
        self._term_counts = []
        self._doc_freq = Counter()

        lengths = []
        for chunk in chunks:
            counts = Counter(tokenize(chunk.text))
            self._term_counts.append(counts)
            self._doc_freq.update(counts.keys())
            lengths.append(sum(counts.values()))
        self._avgdl = sum(lengths) / len(lengths) if lengths else 0.0

    def search(self, query: str, top_k: int = 5) -> list[RetrievalResult]:
        if not self._chunks:
            return []

        query_terms = tokenize(query)
        scored: list[RetrievalResult] = []
        total_docs = len(self._chunks)

        for chunk, counts in zip(self._chunks, self._term_counts, strict=True):
            doc_len = sum(counts.values()) or 1
            score = 0.0
            for term in query_terms:
                freq = counts.get(term, 0)
                if freq == 0:
                    continue
                idf = math.log(1 + (total_docs - self._doc_freq[term] + 0.5) / (self._doc_freq[term] + 0.5))
                denom = freq + self.k1 * (1 - self.b + self.b * doc_len / (self._avgdl or 1))
                score += idf * freq * (self.k1 + 1) / denom
            if score > 0:
                scored.append(RetrievalResult(chunk=chunk, score=score))

        return sorted(scored, key=lambda result: result.score, reverse=True)[:top_k]

