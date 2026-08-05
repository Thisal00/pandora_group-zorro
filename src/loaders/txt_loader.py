"""Plain-text loading with controlled encoding fallback."""

from __future__ import annotations

import codecs
from pathlib import Path

from src.loaders.base import BaseLoader, EmptyDocumentError, LoaderError, calculate_content_hash, create_document_id
from src.preprocessing import clean_text
from src.schemas import DocumentRecord


class TXTLoaderError(LoaderError):
    """Raised when a text file cannot be decoded safely."""


def _decode_text(raw: bytes) -> tuple[str, str]:
    if raw.startswith(codecs.BOM_UTF8):
        return raw.decode("utf-8-sig"), "utf-8-sig"
    for encoding in ("utf-8", "cp1252"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise TXTLoaderError("unable to decode TXT file as UTF-8 or Windows-1252")


def _logical_parts(text: str, target_size: int = 20_000) -> list[str]:
    """Group very long text at paragraph boundaries without RAG chunking."""

    if len(text) <= target_size:
        return [text]
    paragraphs = text.split("\n\n")
    parts: list[str] = []
    current: list[str] = []
    current_size = 0
    for paragraph in paragraphs:
        addition = len(paragraph) + (2 if current else 0)
        if current and current_size + addition > target_size:
            parts.append("\n\n".join(current))
            current = []
            current_size = 0
        current.append(paragraph)
        current_size += addition
    if current:
        parts.append("\n\n".join(current))
    return parts


class TXTLoader(BaseLoader):
    """Extract one or more layout-preserving records from plain text."""

    file_type = "txt"

    def load(self, path: Path) -> list[DocumentRecord]:
        """Decode text, retain paragraphs, and reject truly empty files."""

        source = self.validate_source(path)
        content_hash = calculate_content_hash(source)
        document_id = create_document_id(source, content_hash)
        try:
            decoded, encoding = _decode_text(source.read_bytes())
        except OSError as exc:
            raise TXTLoaderError(f"unable to read TXT file: {exc}") from exc
        text = clean_text(decoded)
        if not text:
            self.diagnostics = {
                "content_sha256": content_hash,
                "encoding": encoding,
                "empty_records": 1,
                "suspicious_records": 0,
                "warnings": [],
            }
            raise EmptyDocumentError("TXT file is empty", self.diagnostics)

        parts = _logical_parts(text)
        self.diagnostics = {
            "content_sha256": content_hash,
            "encoding": encoding,
            "logical_parts": len(parts),
            "empty_records": 0,
            "suspicious_records": 0,
            "warnings": [],
        }
        return [
            DocumentRecord(
                document_id=document_id,
                filename=source.name,
                file_type=self.file_type,
                source_path=str(source),
                record_index=index,
                text=part,
                page_number=None,
                section_title=None,
                row_number=None,
                metadata={
                    "content_sha256": content_hash,
                    "detected_encoding": encoding,
                    "logical_part_count": len(parts),
                },
                warnings=[],
            )
            for index, part in enumerate(parts)
        ]
