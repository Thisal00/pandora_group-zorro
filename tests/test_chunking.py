import pytest

from src.chunking import chunk_source_block, chunk_source_blocks
from src.models import SourceBlock


def test_short_block_creates_one_chunk() -> None:
    block = SourceBlock(
        document_name="reef_report.pdf",
        file_type="pdf",
        page_number=4,
        section_title="Water Quality",
        text="Dissolved oxygen declined near the eastern reef.",
    )

    chunks = chunk_source_block(block)

    assert len(chunks) == 1
    assert chunks[0].document_id == "reef_report.pdf"
    assert chunks[0].metadata["page_number"] == "4"
    assert chunks[0].metadata["section_title"] == "Water Quality"


def test_long_block_uses_overlap() -> None:
    words = [f"word{i}" for i in range(20)]

    block = SourceBlock(
        document_name="report.txt",
        file_type="txt",
        text=" ".join(words),
    )

    chunks = chunk_source_block(
        block,
        chunk_size=10,
        overlap=2,
    )

    assert len(chunks) == 3

    first_words = chunks[0].text.split()
    second_words = chunks[1].text.split()

    assert first_words[-2:] == second_words[:2]


def test_metadata_is_preserved() -> None:
    block = SourceBlock(
        document_name="measurements.csv",
        file_type="csv",
        row_start=1,
        row_end=25,
        text="location oxygen algae",
    )

    chunk = chunk_source_block(block)[0]

    assert chunk.metadata["row_start"] == "1"
    assert chunk.metadata["row_end"] == "25"
    assert chunk.metadata["file_type"] == "csv"


def test_chunk_ids_are_stable() -> None:
    block = SourceBlock(
        document_name="report.txt",
        file_type="txt",
        text="Water quality remains stable.",
    )

    first = chunk_source_block(block)[0]
    second = chunk_source_block(block)[0]

    assert first.id == second.id


def test_invalid_overlap_is_rejected() -> None:
    block = SourceBlock(
        document_name="report.txt",
        file_type="txt",
        text="Water quality.",
    )

    with pytest.raises(ValueError, match="smaller than chunk_size"):
        chunk_source_block(block, chunk_size=10, overlap=10)


def test_multiple_blocks_are_chunked() -> None:
    blocks = [
        SourceBlock("one.txt", "txt", "First document"),
        SourceBlock("two.txt", "txt", "Second document"),
    ]

    chunks = chunk_source_blocks(blocks)

    assert len(chunks) == 2