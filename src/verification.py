from __future__ import annotations

import re
from dataclasses import dataclass

from .bm25_store import tokenize
from .models import RetrievalResult


STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does",
    "for", "from", "how", "in", "is", "it", "of", "on", "or", "that",
    "the", "this", "to", "was", "were", "what", "when", "where", "which",
    "who", "why", "with",
}
CITATION_RE = re.compile(r"\[Source\s+(\d+)\]", re.IGNORECASE)


@dataclass(frozen=True)
class EvidenceAssessment:
    sufficient: bool
    confidence: float
    query_coverage: float
    supporting_chunks: int
    matched_terms: tuple[str, ...]
    missing_numeric_terms: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class AnswerVerification:
    valid: bool
    citation_numbers: tuple[int, ...]
    invalid_citation_numbers: tuple[int, ...]
    reason: str


def meaningful_terms(text: str) -> set[str]:
    """Return useful lowercase terms for deterministic grounding checks."""
    return {
        term
        for term in tokenize(text)
        if term not in STOP_WORDS and (len(term) >= 3 or term.isdigit())
    }


def assess_evidence(
    query: str,
    evidence: list[RetrievalResult],
    min_query_coverage: float = 0.45,
    max_chunks: int = 5,
) -> EvidenceAssessment:
    """Estimate whether retrieved passages contain query-specific evidence.

    RRF scores are relative rankings, so this gate primarily uses query-term
    coverage. Numeric terms are treated as critical because dates, incident
    numbers, measurements, and codes should not be answered approximately.
    """
    if not query.strip():
        return EvidenceAssessment(False, 0.0, 0.0, 0, (), (), "The query is empty.")

    if not evidence:
        return EvidenceAssessment(False, 0.0, 0.0, 0, (), (), "No evidence was retrieved.")

    query_terms = meaningful_terms(query)
    if not query_terms:
        return EvidenceAssessment(
            False,
            0.0,
            0.0,
            0,
            (),
            (),
            "The query contains no meaningful searchable terms.",
        )

    matched_terms: set[str] = set()
    supporting_chunks = 0
    selected = evidence[:max_chunks]

    for result in selected:
        chunk_terms = meaningful_terms(result.chunk.text)
        overlap = {
            query_term
            for query_term in query_terms
            if any(
                query_term == chunk_term
                or (
                    not query_term.isdigit()
                    and not chunk_term.isdigit()
                    and min(len(query_term), len(chunk_term)) >= 5
                    and (
                        query_term.startswith(chunk_term)
                        or chunk_term.startswith(query_term)
                    )
                )
                for chunk_term in chunk_terms
            )
        }
        if overlap:
            supporting_chunks += 1
            matched_terms.update(overlap)

    numeric_terms = {term for term in query_terms if term.isdigit()}
    missing_numeric_terms = numeric_terms - matched_terms
    query_coverage = len(matched_terms) / len(query_terms)
    required_matches = 1 if len(query_terms) <= 2 else 2

    retrieval_strength = 0.0
    if selected:
        retrieval_strength = sum(
            max(0.0, min(1.0, result.score))
            for result in selected
        ) / len(selected)

    support_strength = min(supporting_chunks / 3.0, 1.0)
    confidence = min(
        1.0,
        0.65 * query_coverage
        + 0.20 * support_strength
        + 0.15 * retrieval_strength,
    )

    sufficient = (
        query_coverage >= min_query_coverage
        and len(matched_terms) >= required_matches
        and supporting_chunks >= 1
        and not missing_numeric_terms
    )

    if missing_numeric_terms:
        reason = "Retrieved evidence is missing numeric terms required by the query."
    elif sufficient:
        reason = "Retrieved evidence covers enough query-specific information."
    else:
        reason = "Retrieved evidence does not cover enough query-specific information."

    return EvidenceAssessment(
        sufficient=sufficient,
        confidence=confidence,
        query_coverage=query_coverage,
        supporting_chunks=supporting_chunks,
        matched_terms=tuple(sorted(matched_terms)),
        missing_numeric_terms=tuple(sorted(missing_numeric_terms)),
        reason=reason,
    )


def has_grounding(query: str, evidence: list[RetrievalResult]) -> bool:
    """Compatibility wrapper for older generation code."""
    return assess_evidence(query, evidence).sufficient


def verify_answer(answer: str, evidence: list[RetrievalResult]) -> AnswerVerification:
    """Validate that an answer contains only valid visible source labels."""
    if not answer.strip():
        return AnswerVerification(False, (), (), "The generated answer is empty.")

    citation_numbers = tuple(int(value) for value in CITATION_RE.findall(answer))
    if not citation_numbers:
        return AnswerVerification(False, (), (), "The answer contains no citations.")

    valid_numbers = set(range(1, len(evidence) + 1))
    invalid = tuple(
        sorted({number for number in citation_numbers if number not in valid_numbers})
    )
    if invalid:
        return AnswerVerification(
            False,
            citation_numbers,
            invalid,
            "The answer refers to source labels that were not supplied.",
        )

    return AnswerVerification(True, citation_numbers, (), "Citations are present and valid.")
