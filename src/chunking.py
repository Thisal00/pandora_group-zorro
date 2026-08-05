from __future__ import annotations

import hashlib
from collections.abc import Iterable

from src.models import Chunk, SourceBlock


DEFAULT_CHUNK_SIZE = 500
DEFAULT_OVERLAP = 75


def _create_chunk_id(
    block: SourceBlock,
    chunk_index: int,
    text: str,
) -> str:
    """Create a stable ID from source metadata and chunk content."""
    payload = "|".join(
        [
            block.document_name,
            block.file_type,
            str(block.page_number),
            str(block.section_title),
            str(block.row_start),
            str(block.row_end),
            str(block.line_start),
            str(block.line_end),
            str(chunk_index),
            text,
        ]
    )

    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    return f"{block.document_name}-{digest}"


def _create_metadata(block: SourceBlock) -> dict[str, str]:
    """Convert SourceBlock metadata into Chroma-compatible values."""
    metadata = {
        "document_name": block.document_name,
        "file_type": block.file_type,
    }

    optional_fields = {
        "page_number": block.page_number,
        "section_title": block.section_title,
        "row_start": block.row_start,
        "row_end": block.row_end,
        "line_start": block.line_start,
        "line_end": block.line_end,
    }

    for key, value in optional_fields.items():
        if value is not None:
            metadata[key] = str(value)

    return metadata


def chunk_source_block(
    block: SourceBlock,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> list[Chunk]:
    """Split one extracted source block using word-based windows."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    if overlap < 0:
        raise ValueError("overlap cannot be negative")

    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    words = block.text.split()

    if not words:
        return []

    step_size = chunk_size - overlap
    chunks: list[Chunk] = []

    for chunk_index, start in enumerate(range(0, len(words), step_size)):
        chunk_words = words[start : start + chunk_size]

        if not chunk_words:
            break

        chunk_text = " ".join(chunk_words).strip()
        metadata = _create_metadata(block)

        metadata["chunk_index"] = str(chunk_index)
        metadata["word_start"] = str(start + 1)
        metadata["word_end"] = str(start + len(chunk_words))

        chunks.append(
            Chunk(
                id=_create_chunk_id(block, chunk_index, chunk_text),
                document_id=block.document_name,
                text=chunk_text,
                metadata=metadata,
            )
        )

        if start + chunk_size >= len(words):
            break

    return chunks


def chunk_source_blocks(
    blocks: Iterable[SourceBlock],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> list[Chunk]:
    """Chunk multiple extracted source blocks while preserving metadata."""
    chunks: list[Chunk] = []

    for block in blocks:
        chunks.extend(
            chunk_source_block(
                block,
                chunk_size=chunk_size,
                overlap=overlap,
            )
        )

    return chunks