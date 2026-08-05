import pytest

from src.ingestion import extract_file


def test_txt_extraction_preserves_line_metadata() -> None:
    content = (
        b"Water Quality Report\n"
        b"\n"
        b"Dissolved oxygen declined near the eastern reef.\n"
        b"Algae density increased during the same period.\n"
    )

    blocks = extract_file("water_report.txt", content)

    assert len(blocks) == 2
    assert blocks[0].document_name == "water_report.txt"
    assert blocks[0].file_type == "txt"
    assert blocks[0].line_start == 1
    assert blocks[0].line_end == 1
    assert "Water Quality Report" in blocks[0].text

    assert blocks[1].line_start == 3
    assert blocks[1].line_end == 4


def test_rejects_unsupported_file_type() -> None:
    with pytest.raises(ValueError, match="Unsupported file type"):
        extract_file("image.png", b"not an image")


def test_extension_is_case_insensitive() -> None:
    blocks = extract_file("REPORT.TXT", b"Water quality is stable.")

    assert len(blocks) == 1
    assert blocks[0].file_type == "txt"


def test_empty_txt_returns_no_blocks() -> None:
    assert extract_file("empty.txt", b"") == []