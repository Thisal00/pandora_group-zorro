"""Central case-insensitive source loader dispatch."""

from __future__ import annotations

from pathlib import Path
from typing import TypeAlias

from src.loaders import CSVLoader, DOCXLoader, PDFLoader, TXTLoader
from src.loaders.base import BaseLoader, LoaderError
from src.schemas import DocumentRecord


class DispatchError(Exception):
    """Base error for failures before format-specific extraction."""


class SourceNotFoundError(DispatchError):
    """Raised when a requested source file does not exist."""


class UnsupportedFormatError(DispatchError):
    """Raised when no loader is registered for a file extension."""


LoaderType: TypeAlias = type[BaseLoader]


class DocumentDispatcher:
    """Select and run the appropriate loader for a single path."""

    loader_types: dict[str, LoaderType] = {
        ".pdf": PDFLoader,
        ".docx": DOCXLoader,
        ".txt": TXTLoader,
        ".csv": CSVLoader,
    }

    def __init__(self) -> None:
        self.last_diagnostics: dict[str, object] = {}

    def load(self, path: Path) -> list[DocumentRecord]:
        """Validate *path*, dispatch by extension, and return normalized records."""

        source = Path(path).expanduser().resolve()
        if not source.exists():
            raise SourceNotFoundError(f"source file does not exist: {source}")
        if not source.is_file():
            raise SourceNotFoundError(f"source path is not a file: {source}")
        loader_type = self.loader_types.get(source.suffix.lower())
        if loader_type is None:
            extension = source.suffix or "<none>"
            raise UnsupportedFormatError(f"unsupported file format: {extension}")

        loader = loader_type()
        try:
            records = loader.load(source)
        except LoaderError as exc:
            self.last_diagnostics = exc.diagnostics or loader.diagnostics
            raise
        self.last_diagnostics = loader.diagnostics
        return records


def dispatch_file(path: Path) -> list[DocumentRecord]:
    """Convenience wrapper returning normalized records for one source file."""

    return DocumentDispatcher().load(path)

