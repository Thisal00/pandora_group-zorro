"""Command-line entry point for fault-tolerant directory ingestion."""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Sequence

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (  # noqa: E402
    DEFAULT_SAMPLE_SIZE,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    REJECTED_DATA_DIR,
    SUPPORTED_EXTENSIONS,
)
from src.ingestion.dispatcher import DocumentDispatcher  # noqa: E402
from src.ingestion.report import IngestionReport  # noqa: E402
from src.ingestion.validator import count_domain_terms, validate_records  # noqa: E402
from src.loaders.base import LoaderError, calculate_content_hash, create_document_id  # noqa: E402
from src.schemas import DocumentRecord  # noqa: E402


LOGGER = logging.getLogger("pandora.ingestion")


class IngestionRunError(RuntimeError):
    """Raised only when a complete ingestion run cannot proceed."""


def _unique_warnings(warnings: list[str]) -> list[str]:
    return list(dict.fromkeys(warning for warning in warnings if warning))


def _copy_to_rejected(source: Path, rejected_dir: Path, content_hash: str | None) -> Path:
    """Copy a failed supported source without overwriting prior rejected files."""

    rejected_dir.mkdir(parents=True, exist_ok=True)
    candidate = rejected_dir / source.name
    if candidate.exists():
        suffix = content_hash[:8] if content_hash else "rejected"
        candidate = rejected_dir / f"{source.stem}-{suffix}{source.suffix}"
        counter = 2
        while candidate.exists():
            candidate = rejected_dir / f"{source.stem}-{suffix}-{counter}{source.suffix}"
            counter += 1
    shutil.copy2(source, candidate)
    return candidate


def _base_file_result(path: Path, input_dir: Path) -> dict[str, Any]:
    try:
        relative_path = str(path.relative_to(input_dir))
    except ValueError:
        relative_path = str(path)
    try:
        file_size = path.stat().st_size
    except OSError:
        file_size = None
    return {
        "filename": path.name,
        "source_path": str(path.resolve()),
        "relative_path": relative_path,
        "file_size_bytes": file_size,
        "file_type": path.suffix.lower().lstrip(".") or None,
        "document_id": None,
        "number_pages": None,
        "number_rows": None,
        "number_sections": None,
        "number_records": 0,
        "extracted_characters": 0,
        "empty_records": 0,
        "suspicious_records": 0,
        "warnings": [],
        "domain_term_counts": {},
        "error_message": None,
        "processing_duration_seconds": 0.0,
    }


def _write_outputs(records: list[DocumentRecord], report: dict[str, Any], output_dir: Path) -> None:
    """Atomically write UTF-8 JSONL records and the JSON run report."""

    output_dir.mkdir(parents=True, exist_ok=True)
    documents_path = output_dir / "documents.jsonl"
    documents_temp = output_dir / "documents.jsonl.tmp"
    report_path = output_dir / "ingestion_report.json"
    report_temp = output_dir / "ingestion_report.json.tmp"
    try:
        with documents_temp.open("w", encoding="utf-8", newline="\n") as output:
            for record in records:
                output.write(json.dumps(record.model_dump(mode="json"), ensure_ascii=False) + "\n")
        with report_temp.open("w", encoding="utf-8", newline="\n") as output:
            json.dump(report, output, ensure_ascii=False, indent=2)
            output.write("\n")
        documents_temp.replace(documents_path)
        report_temp.replace(report_path)
    except OSError as exc:
        raise IngestionRunError(f"unable to write ingestion outputs: {exc}") from exc


def ingest_directory(
    input_dir: Path,
    output_dir: Path,
    rejected_dir: Path,
    *,
    copy_rejected: bool = True,
) -> tuple[list[DocumentRecord], dict[str, Any]]:
    """Ingest a directory recursively while isolating individual file failures."""

    input_dir = Path(input_dir).expanduser().resolve()
    output_dir = Path(output_dir).expanduser().resolve()
    rejected_dir = Path(rejected_dir).expanduser().resolve()
    if not input_dir.exists():
        raise IngestionRunError(f"input directory does not exist: {input_dir}")
    if not input_dir.is_dir():
        raise IngestionRunError(f"input path is not a directory: {input_dir}")

    try:
        discovered = sorted(
            (path for path in input_dir.rglob("*") if path.is_file()),
            key=lambda path: str(path).lower(),
        )
    except OSError as exc:
        raise IngestionRunError(f"unable to scan input directory: {exc}") from exc

    run_start = time.perf_counter()
    report = IngestionReport(input_directory=input_dir)
    all_records: list[DocumentRecord] = []
    seen_hashes: dict[str, Path] = {}

    for path in discovered:
        file_start = time.perf_counter()
        result = _base_file_result(path, input_dir)
        extension = path.suffix.lower()
        if extension not in SUPPORTED_EXTENSIONS:
            result.update(
                status="unsupported",
                error_message=f"unsupported file format: {path.suffix or '<none>'}",
            )
            result["processing_duration_seconds"] = round(time.perf_counter() - file_start, 6)
            report.add_file(result)
            LOGGER.warning("Unsupported file: %s", path)
            continue

        content_hash: str | None = None
        try:
            content_hash = calculate_content_hash(path)
            result["document_id"] = create_document_id(path, content_hash)
            if content_hash in seen_hashes:
                result.update(
                    status="duplicate",
                    duplicate_of=str(seen_hashes[content_hash].resolve()),
                )
                LOGGER.info("Duplicate file skipped: %s", path)
            else:
                seen_hashes[content_hash] = path
                dispatcher = DocumentDispatcher()
                try:
                    records = dispatcher.load(path)
                    validate_records(records)
                except Exception:
                    diagnostics = dispatcher.last_diagnostics
                    result["number_pages"] = diagnostics.get("total_pages")
                    result["number_rows"] = diagnostics.get("rows")
                    result["number_sections"] = diagnostics.get("sections")
                    result["empty_records"] = int(diagnostics.get("empty_records", 0))
                    result["suspicious_records"] = int(diagnostics.get("suspicious_records", 0))
                    result["warnings"] = list(diagnostics.get("warnings", []))
                    raise

                diagnostics = dispatcher.last_diagnostics
                record_warnings = [warning for record in records for warning in record.warnings]
                warnings = _unique_warnings(list(diagnostics.get("warnings", [])) + record_warnings)
                extracted_characters = sum(len(record.text) for record in records)
                result.update(
                    status="success_with_warnings" if warnings else "success",
                    document_id=records[0].document_id,
                    number_pages=diagnostics.get("total_pages"),
                    number_rows=diagnostics.get("rows"),
                    number_sections=diagnostics.get("sections"),
                    number_records=len(records),
                    extracted_characters=extracted_characters,
                    empty_records=int(diagnostics.get("empty_records", 0)),
                    suspicious_records=int(diagnostics.get("suspicious_records", 0)),
                    warnings=warnings,
                    domain_term_counts=count_domain_terms(records),
                )
                all_records.extend(records)
                LOGGER.info("Ingested %s (%d records)", path, len(records))
        except Exception as exc:
            if result.get("status") != "duplicate":
                result["status"] = "failed"
                result["error_message"] = str(exc)
                if isinstance(exc, LoaderError) and exc.diagnostics:
                    diagnostics = exc.diagnostics
                    result["number_pages"] = diagnostics.get("total_pages")
                    result["number_rows"] = diagnostics.get("rows")
                    result["number_sections"] = diagnostics.get("sections")
                    result["empty_records"] = int(diagnostics.get("empty_records", 0))
                    result["suspicious_records"] = int(diagnostics.get("suspicious_records", 0))
                    result["warnings"] = list(diagnostics.get("warnings", []))
                if copy_rejected:
                    try:
                        rejected_path = _copy_to_rejected(path, rejected_dir, content_hash)
                        result["rejected_path"] = str(rejected_path.resolve())
                    except OSError as copy_error:
                        result["warnings"] = _unique_warnings(
                            list(result["warnings"]) + [f"unable to copy rejected file: {copy_error}"]
                        )
                LOGGER.error("Failed to ingest %s: %s", path, exc)
        result["processing_duration_seconds"] = round(time.perf_counter() - file_start, 6)
        report.add_file(result)

    report.processing_duration_seconds = time.perf_counter() - run_start
    report_dict = report.to_dict()
    _write_outputs(all_records, report_dict, output_dir)
    return all_records, report_dict


def _sample_records(records: list[DocumentRecord], sample_size: int) -> list[DocumentRecord]:
    if sample_size <= 0 or not records:
        return []
    candidates = [records[0], records[len(records) // 2], records[-1]]
    candidates.extend(record for record in records if record.warnings)
    samples: list[DocumentRecord] = []
    seen: set[tuple[str, int]] = set()
    for record in candidates:
        key = (record.document_id, record.record_index)
        if key not in seen:
            seen.add(key)
            samples.append(record)
        if len(samples) >= sample_size:
            break
    return samples


def _record_reference(record: DocumentRecord) -> str:
    if record.page_number is not None:
        return f"page {record.page_number}"
    if record.section_title:
        return f"section {record.section_title}"
    if record.row_number is not None:
        return f"row {record.row_number}"
    return f"record {record.record_index + 1}"


def print_summary(report: dict[str, Any], records: list[DocumentRecord], sample_size: int) -> None:
    """Print concise per-file results, run totals, and representative records."""

    for entry in report["files"]:
        filename = entry["filename"]
        status = entry["status"]
        if status in {"success", "success_with_warnings"}:
            print(f"[OK] {filename} — {entry['number_records']} records")
            for warning in entry["warnings"]:
                print(f"[WARNING] {filename} — {warning}")
        elif status == "duplicate":
            print(f"[DUPLICATE] {filename} — duplicate of {entry['duplicate_of']}")
        elif status == "unsupported":
            print(f"[UNSUPPORTED] {filename} — {entry['error_message']}")
        else:
            print(f"[FAILED] {filename} — {entry['error_message']}")

    print("\nSummary:")
    print(f"Files discovered: {report['number_discovered_files']}")
    print(f"Successful: {report['number_successful_files']}")
    print(f"Warnings: {report['number_files_with_warnings']}")
    print(f"Failed: {report['number_failed_files']}")
    print(f"Duplicates: {report['number_duplicates']}")
    print(f"Unsupported: {report['number_unsupported_files']}")
    print(f"Records written: {report['total_extracted_records']}")

    samples = _sample_records(records, sample_size)
    if samples:
        print("\nRepresentative samples:")
    for record in samples:
        preview = " ".join(record.text.split())
        if len(preview) > 160:
            preview = preview[:157].rstrip() + "..."
        print(
            f"- {record.filename} | {_record_reference(record)} | "
            f"{len(record.text)} characters | {preview}"
        )


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""

    parser = argparse.ArgumentParser(description="Ingest Pandora source documents into normalized JSONL.")
    parser.add_argument("--input-dir", type=Path, default=RAW_DATA_DIR)
    parser.add_argument("--output-dir", type=Path, default=PROCESSED_DATA_DIR)
    parser.add_argument("--rejected-dir", type=Path, default=REJECTED_DATA_DIR)
    parser.add_argument("--sample-size", type=int, default=DEFAULT_SAMPLE_SIZE)
    parser.add_argument("--verbose", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run ingestion and return non-zero only for run-level fatal failures."""

    args = build_parser().parse_args(argv)
    if args.sample_size < 0:
        print("[FATAL] --sample-size must be zero or greater", file=sys.stderr)
        return 2
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )
    try:
        records, report = ingest_directory(args.input_dir, args.output_dir, args.rejected_dir)
    except IngestionRunError as exc:
        print(f"[FATAL] {exc}", file=sys.stderr)
        return 2
    print_summary(report, records, args.sample_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
