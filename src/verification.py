from __future__ import annotations

from .bm25_store import tokenize
from .models import RetrievalResult


def has_grounding(query: str, evidence: list[RetrievalResult], min_overlap: int = 1) -> bool:
    if not evidence:
        return False
    query_terms = set(tokenize(query))
    evidence_terms = set()
    for result in evidence:
        evidence_terms.update(tokenize(result.chunk.text))
    return len(query_terms & evidence_terms) >= min_overlap

