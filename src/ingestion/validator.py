"""Record validation and lightweight domain extraction checks."""

from __future__ import annotations

import re
from collections.abc import Iterable

from src.schemas import DocumentRecord


DOMAIN_TERMS: tuple[str, ...] = (
    "pH",
    "nitrate",
    "phosphate",
    "dissolved oxygen",
    "turbidity",
    "chlorophyll-a",
    "algae",
    "eutrophication",
    "biofiltration",
    "activated carbon",
    "membrane filtration",
    "heavy metals",
)

_DOMAIN_PATTERNS = {
    term: re.compile(
        r"(?<!\w)" + (r"chlorophyll[-‐‑‒–—]?a" if term == "chlorophyll-a" else re.escape(term)) + r"(?!\w)",
        re.IGNORECASE,
    )
    for term in DOMAIN_TERMS
}


class RecordValidationError(ValueError):
    """Raised when a loader returns an inconsistent record collection."""


def validate_records(records: list[DocumentRecord]) -> None:
    """Check non-empty, same-document records with consecutive indices."""

    if not records:
        raise RecordValidationError("loader returned no records")
    document_ids = {record.document_id for record in records}
    if len(document_ids) != 1:
        raise RecordValidationError("records from one file have inconsistent document IDs")
    expected_indices = list(range(len(records)))
    actual_indices = [record.record_index for record in records]
    if actual_indices != expected_indices:
        raise RecordValidationError("record indices must be consecutive and zero-based")
    if any(not record.text.strip() for record in records):
        raise RecordValidationError("empty final record detected")


def count_domain_terms(records_or_text: Iterable[DocumentRecord] | str) -> dict[str, int]:
    """Count extraction-sanity terms case-insensitively without semantic inference."""

    if isinstance(records_or_text, str):
        text = records_or_text
    else:
        text = "\n".join(record.text for record in records_or_text)
    return {term: len(pattern.findall(text)) for term, pattern in _DOMAIN_PATTERNS.items()}

