"""Shared loader interfaces, errors, and document identity helpers."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from src.schemas import DocumentRecord


class LoaderError(Exception):
    """Raised when a supported source cannot be extracted safely."""

    def __init__(self, message: str, diagnostics: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.diagnostics = diagnostics or {}


class EmptyDocumentError(LoaderError):
    """Raised when a source contains no valid extractable text or rows."""


def calculate_content_hash(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Return the complete SHA-256 hex digest for a file's bytes."""

    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_filename(path: Path) -> str:
    """Convert a source filename stem into a stable, readable slug."""

    decomposed = unicodedata.normalize("NFKD", path.stem)
    ascii_name = decomposed.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    return slug or "document"


def create_document_id(path: Path, content_hash: str | None = None) -> str:
    """Create a stable ID from the normalized filename and source hash."""

    digest = content_hash or calculate_content_hash(path)
    return f"{normalize_filename(path)}-{digest[:8]}"


class BaseLoader(ABC):
    """Abstract interface implemented by all source loaders."""

    file_type: str

    def __init__(self) -> None:
        self.diagnostics: dict[str, Any] = {}

    @abstractmethod
    def load(self, path: Path) -> list[DocumentRecord]:
        """Extract and normalize records from *path*."""

    @staticmethod
    def validate_source(path: Path) -> Path:
        """Ensure a loader received an existing regular file."""

        resolved = Path(path).expanduser().resolve()
        if not resolved.exists():
            raise LoaderError(f"source file does not exist: {resolved}")
        if not resolved.is_file():
            raise LoaderError(f"source path is not a file: {resolved}")
        return resolved

