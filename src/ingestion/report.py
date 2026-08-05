"""Serializable ingestion-run reporting helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.ingestion.validator import DOMAIN_TERMS


@dataclass
class IngestionReport:
    """Accumulate per-file results and calculate final run totals."""

    input_directory: Path
    run_timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    files: list[dict[str, Any]] = field(default_factory=list)
    processing_duration_seconds: float = 0.0

    def add_file(self, result: dict[str, Any]) -> None:
        """Append one fully described per-file result."""

        self.files.append(result)

    def to_dict(self) -> dict[str, Any]:
        """Return the complete JSON-serializable report."""

        statuses = [entry["status"] for entry in self.files]
        successes = sum(status in {"success", "success_with_warnings"} for status in statuses)
        warning_files = sum(status == "success_with_warnings" for status in statuses)
        term_counts = {term: 0 for term in DOMAIN_TERMS}
        for entry in self.files:
            for term, count in entry.get("domain_term_counts", {}).items():
                term_counts[term] = term_counts.get(term, 0) + int(count)
        return {
            "run_timestamp": self.run_timestamp,
            "input_directory": str(self.input_directory.resolve()),
            "number_discovered_files": len(self.files),
            "number_supported_files": sum(
                status not in {"unsupported"} for status in statuses
            ),
            "number_successful_files": successes,
            "number_files_with_warnings": warning_files,
            "number_failed_files": statuses.count("failed"),
            "number_unsupported_files": statuses.count("unsupported"),
            "number_duplicates": statuses.count("duplicate"),
            "total_extracted_records": sum(int(entry.get("number_records", 0)) for entry in self.files),
            "total_extracted_characters": sum(
                int(entry.get("extracted_characters", 0)) for entry in self.files
            ),
            "domain_term_counts": term_counts,
            "processing_duration_seconds": round(self.processing_duration_seconds, 6),
            "files": self.files,
        }
