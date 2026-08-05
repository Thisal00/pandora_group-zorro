from __future__ import annotations

from dataclasses import dataclass

from .bm25_store import tokenize
from .models import RetrievalResult


STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "do",
    "does",
    "for",
    "from",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
}


@dataclass(frozen=True)
class EvidenceAssessment:
    sufficient: bool
    confidence: float
    query_coverage: float
    supporting_chunks: int
    matched_terms: tuple[str, ...]
    reason: str


def meaningful_terms(text: str) -> set[str]:
    """Return useful query terms for deterministic evidence checking."""
    return {
        term
        for term in tokenize(text)
        if term not in STOP_WORDS
        and (len(term) >= 3 or term.isdigit())
    }


def assess_evidence(
    query: str,
    evidence: list[RetrievalResult],
    min_query_coverage: float = 0.45,
    min_supporting_chunks: int = 1,
    max_chunks: int = 5,
) -> EvidenceAssessment:
    """Check whether retrieved chunks contain enough query-specific evidence."""
    if not query.strip():
        return EvidenceAssessment(
            sufficient=False,
            confidence=0.0,
            query_coverage=0.0,
            supporting_chunks=0,
            matched_terms=(),
            reason="The query is empty.",
        )

    if not evidence:
        return EvidenceAssessment(
            sufficient=False,
            confidence=0.0,
            query_coverage=0.0,
            supporting_chunks=0,
            matched_terms=(),
            reason="No evidence was retrieved.",
        )

    query_terms = meaningful_terms(query)

    if not query_terms:
        return EvidenceAssessment(
            sufficient=False,
            confidence=0.0,
            query_coverage=0.0,
            supporting_chunks=0,
            matched_terms=(),
            reason="The query contains no meaningful searchable terms.",
        )

    matched_terms: set[str] = set()
    supporting_chunks = 0

    for result in evidence[:max_chunks]:
        chunk_terms = meaningful_terms(result.chunk.text)
        overlap = query_terms & chunk_terms

        if overlap:
            supporting_chunks += 1
            matched_terms.update(overlap)

    query_coverage = len(matched_terms) / len(query_terms)

    support_strength = min(
        supporting_chunks / max(min_supporting_chunks + 1, 2),
        1.0,
    )

    confidence = min(
        1.0,
        (0.75 * query_coverage)
        + (0.25 * support_strength),
    )

    sufficient = (
        query_coverage >= min_query_coverage
        and supporting_chunks >= min_supporting_chunks
    )

    if sufficient:
        reason = "Retrieved evidence covers enough query-specific terms."
    else:
        reason = (
            "Retrieved evidence does not cover enough "
            "query-specific information."
        )

    return EvidenceAssessment(
        sufficient=sufficient,
        confidence=confidence,
        query_coverage=query_coverage,
        supporting_chunks=supporting_chunks,
        matched_terms=tuple(sorted(matched_terms)),
        reason=reason,
    )


def has_grounding(
    query: str,
    evidence: list[RetrievalResult],
) -> bool:
    """Compatibility wrapper used by the generation layer."""
    return assess_evidence(query, evidence).sufficient