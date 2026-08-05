"""CSV loading with source-faithful string values and row references."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.loaders.base import BaseLoader, EmptyDocumentError, LoaderError, calculate_content_hash, create_document_id
from src.preprocessing import clean_text
from src.schemas import DocumentRecord


class CSVLoaderError(LoaderError):
    """Raised when a CSV cannot be parsed reliably."""


def _read_csv(path: Path) -> tuple[pd.DataFrame, dict[str, str]]:
    """Read values as strings while returning separately inferred dtypes."""

    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=True)
        inferred = pd.read_csv(path, keep_default_na=True)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        raise CSVLoaderError(f"unable to parse CSV: {exc}") from exc
    except OSError as exc:
        raise CSVLoaderError(f"unable to read CSV: {exc}") from exc
    dtypes = {str(column): str(dtype) for column, dtype in inferred.dtypes.items()}
    return frame, dtypes


def _display_value(value: Any) -> str:
    if pd.isna(value):
        return "Not provided"
    cleaned = clean_text(str(value)).replace("\n", " ")
    return cleaned if cleaned else "Not provided"


class CSVLoader(BaseLoader):
    """Convert each source data row into a retrieval-oriented record."""

    file_type = "csv"

    def load(self, path: Path) -> list[DocumentRecord]:
        """Preserve columns, values, and one-based physical source row numbers."""

        source = self.validate_source(path)
        content_hash = calculate_content_hash(source)
        document_id = create_document_id(source, content_hash)
        frame, data_types = _read_csv(source)
        columns = [str(column) for column in frame.columns]
        row_count = len(frame)
        column_count = len(columns)
        missing_counts = {str(column): int(count) for column, count in frame.isna().sum().items()}
        csv_metadata = {
            "content_sha256": content_hash,
            "row_count": row_count,
            "column_count": column_count,
            "columns": columns,
            "data_types": data_types,
            "missing_value_counts": missing_counts,
        }
        self.diagnostics = {
            **csv_metadata,
            "rows": row_count,
            "empty_records": 0,
            "suspicious_records": 0,
            "warnings": [],
        }
        if row_count == 0:
            raise EmptyDocumentError("CSV contains a header but no data rows", self.diagnostics)
        if column_count == 0:
            raise EmptyDocumentError("CSV contains no columns", self.diagnostics)

        records: list[DocumentRecord] = []
        for index, (_, row) in enumerate(frame.iterrows()):
            pairs = [f"{column}: {_display_value(row[column])}" for column in columns]
            text = clean_text("Monitoring record. " + ". ".join(pairs) + ".")
            records.append(
                DocumentRecord(
                    document_id=document_id,
                    filename=source.name,
                    file_type=self.file_type,
                    source_path=str(source),
                    record_index=index,
                    text=text,
                    page_number=None,
                    section_title=None,
                    row_number=index + 2,
                    metadata=csv_metadata,
                    warnings=[],
                )
            )
        return records
