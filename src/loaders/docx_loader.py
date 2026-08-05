"""DOCX extraction preserving heading context, lists, and tables."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from docx import Document
from docx.document import Document as DocumentObject
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from src.loaders.base import BaseLoader, EmptyDocumentError, LoaderError, calculate_content_hash, create_document_id
from src.preprocessing import clean_text
from src.schemas import DocumentRecord


class DOCXLoaderError(LoaderError):
    """Raised when a DOCX package is damaged or unreadable."""


def _iter_block_items(document: DocumentObject) -> Iterator[Paragraph | Table]:
    """Yield paragraphs and tables in their original body order."""

    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, document)
        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


def _table_lines(table: Table) -> list[str]:
    """Convert table rows to readable pipe-separated text."""

    lines: list[str] = []
    for row in table.rows:
        cells = [clean_text(cell.text).replace("\n", " ") for cell in row.cells]
        if any(cells):
            lines.append(" | ".join(value or "Not provided" for value in cells))
    return lines


class DOCXLoader(BaseLoader):
    """Group ordered DOCX content into practical heading-level records."""

    file_type = "docx"
    heading_pattern = re.compile(r"^Heading\s+[1-9]\d*$", re.IGNORECASE)

    def load(self, path: Path) -> list[DocumentRecord]:
        """Extract paragraphs and tables while associating nearest headings."""

        source = self.validate_source(path)
        content_hash = calculate_content_hash(source)
        document_id = create_document_id(source, content_hash)
        try:
            document = Document(source)
        except Exception as exc:
            raise DOCXLoaderError(f"unable to open DOCX archive: {exc}") from exc

        sections: list[tuple[str | None, list[str]]] = []
        current_heading: str | None = None
        current_content: list[str] = []
        paragraph_count = 0
        table_count = 0

        def flush() -> None:
            nonlocal current_content
            if current_content:
                sections.append((current_heading, current_content))
                current_content = []

        for block in _iter_block_items(document):
            if isinstance(block, Paragraph):
                text = clean_text(block.text)
                if not text:
                    continue
                paragraph_count += 1
                style_name = block.style.name if block.style is not None else ""
                if self.heading_pattern.match(style_name):
                    flush()
                    current_heading = text
                    current_content = [text]
                else:
                    if style_name.lower().startswith("list"):
                        text = f"- {text}"
                    current_content.append(text)
            else:
                table_count += 1
                lines = _table_lines(block)
                if lines:
                    current_content.extend(lines)
        flush()

        records: list[DocumentRecord] = []
        for section_title, content in sections:
            text = clean_text("\n\n".join(content))
            if not text:
                continue
            records.append(
                DocumentRecord(
                    document_id=document_id,
                    filename=source.name,
                    file_type=self.file_type,
                    source_path=str(source),
                    record_index=len(records),
                    text=text,
                    page_number=None,
                    section_title=section_title,
                    row_number=None,
                    metadata={
                        "content_sha256": content_hash,
                        "section_count": len(sections),
                        "paragraph_count": paragraph_count,
                        "table_count": table_count,
                    },
                    warnings=[],
                )
            )

        self.diagnostics = {
            "content_sha256": content_hash,
            "sections": len(records),
            "paragraphs": paragraph_count,
            "tables": table_count,
            "empty_records": 0,
            "suspicious_records": 0,
            "warnings": [],
        }
        if not records:
            raise EmptyDocumentError("DOCX contains no extractable text or table rows", self.diagnostics)
        return records
