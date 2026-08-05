"""Tests for dispatch and complete run behavior."""

import json
from pathlib import Path

import pytest

from scripts.ingest import ingest_directory
from src.ingestion.dispatcher import DocumentDispatcher, UnsupportedFormatError


def test_dispatcher_handles_extensions_case_insensitively(tmp_path: Path) -> None:
    source = tmp_path / "NOTES.TXT"
    source.write_text("Activated carbon removes contaminants.", encoding="utf-8")

    records = DocumentDispatcher().load(source)

    assert len(records) == 1
    assert records[0].file_type == "txt"


def test_unsupported_format_is_rejected_clearly(tmp_path: Path) -> None:
    source = tmp_path / "image.png"
    source.write_bytes(b"not an ingestion source")

    with pytest.raises(UnsupportedFormatError, match=r"unsupported file format: \.png"):
        DocumentDispatcher().load(source)


def test_duplicate_detection_and_jsonl_validity(tmp_path: Path) -> None:
    input_dir = tmp_path / "raw"
    output_dir = tmp_path / "processed"
    rejected_dir = tmp_path / "rejected"
    input_dir.mkdir()
    content = "Biofiltration protects marine life."
    (input_dir / "first.txt").write_text(content, encoding="utf-8")
    (input_dir / "copy.txt").write_text(content, encoding="utf-8")
    (input_dir / "unsupported.bin").write_bytes(b"unsupported")

    records, report = ingest_directory(input_dir, output_dir, rejected_dir)

    assert len(records) == 1
    assert report["number_duplicates"] == 1
    assert report["number_successful_files"] == 1
    assert report["number_unsupported_files"] == 1
    jsonl_path = output_dir / "documents.jsonl"
    lines = jsonl_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    parsed = json.loads(lines[0])
    assert parsed["text"] == content
    saved_report = json.loads((output_dir / "ingestion_report.json").read_text(encoding="utf-8"))
    assert saved_report["total_extracted_records"] == 1

