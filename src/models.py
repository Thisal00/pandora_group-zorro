from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class SourceBlock:
    document_name: str
    file_type: str
    text: str

    page_number: Optional[int] = None
    section_title: Optional[str] = None

    row_start: Optional[int] = None
    row_end: Optional[int] = None

    line_start: Optional[int] = None
    line_end: Optional[int] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Document:
    id: str
    text: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Chunk:
    id: str
    document_id: str
    text: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalResult:
    chunk: Chunk
    score: float


@dataclass(frozen=True)
class GeneratedResponse:
    answer: str
    citations: list[str]
    refused: bool = False
    confidence: float = 0.0
    verified: bool = False
