"""PDF extraction with one normalized record per meaningful page."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import fitz

from src.loaders.base import BaseLoader, EmptyDocumentError, LoaderError, calculate_content_hash, create_document_id
from src.preprocessing import clean_text
from src.schemas import DocumentRecord


class PDFLoaderError(LoaderError):
    """Raised when PyMuPDF cannot safely extract a PDF."""


class PDFLoader(BaseLoader):
    """Extract PDF text independently for each one-based source page."""

    file_type = "pdf"
    suspicious_character_threshold = 40

    @staticmethod
    def _is_meaningful(text: str) -> bool:
        return any(character.isalnum() for character in text)

    def load(self, path: Path) -> list[DocumentRecord]:
        """Return one record for each PDF page with meaningful text."""

        source = self.validate_source(path)
        content_hash = calculate_content_hash(source)
        document_id = create_document_id(source, content_hash)
        pdf: fitz.Document | None = None
        pages: list[dict[str, Any]] = []
        empty_pages: list[int] = []
        suspicious_pages: list[int] = []
        total_pages = 0

        try:
            pdf = fitz.open(source)
            if pdf.needs_pass:
                raise PDFLoaderError("PDF is encrypted and requires a password")
            total_pages = pdf.page_count
            for page_index in range(total_pages):
                page_number = page_index + 1
                raw_text = pdf.load_page(page_index).get_text("text")
                text = clean_text(raw_text, repair_line_wraps=True)
                if not self._is_meaningful(text):
                    empty_pages.append(page_number)
                    continue
                warnings: list[str] = []
                if len(text) < self.suspicious_character_threshold:
                    suspicious_pages.append(page_number)
                    warnings.append(
                        f"page {page_number} has very little extractable text; it may contain scanned content"
                    )
                pages.append(
                    {
                        "page_number": page_number,
                        "text": text,
                        "warnings": warnings,
                        "page_character_count": len(text),
                    }
                )
        except PDFLoaderError:
            raise
        except Exception as exc:
            raise PDFLoaderError(f"unable to open or extract PDF: {exc}") from exc
        finally:
            if pdf is not None:
                pdf.close()

        extracted_characters = sum(page["page_character_count"] for page in pages)
        common_metadata = {
            "content_sha256": content_hash,
            "total_pages": total_pages,
            "extracted_character_count": extracted_characters,
            "empty_pages": empty_pages,
            "suspicious_pages": suspicious_pages,
        }
        warnings = [
            f"page {number} has no extractable text; scanned content may require OCR"
            for number in empty_pages
        ]
        self.diagnostics = {
            **common_metadata,
            "empty_records": len(empty_pages),
            "suspicious_records": len(suspicious_pages),
            "warnings": warnings
            + [warning for page in pages for warning in page["warnings"]],
        }
        if not pages:
            raise EmptyDocumentError(
                "PDF contains no extractable text; scanned content may require OCR",
                diagnostics=self.diagnostics,
            )

        return [
            DocumentRecord(
                document_id=document_id,
                filename=source.name,
                file_type=self.file_type,
                source_path=str(source),
                record_index=record_index,
                text=page["text"],
                page_number=page["page_number"],
                section_title=None,
                row_number=None,
                metadata={
                    **common_metadata,
                    "page_character_count": page["page_character_count"],
                },
                warnings=page["warnings"],
            )
            for record_index, page in enumerate(pages)
        ]

