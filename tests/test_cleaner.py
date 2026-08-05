"""Tests for stable identity, conservative cleaning, and schema validation."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from src.loaders.base import create_document_id
from src.preprocessing import clean_text
from src.schemas import DocumentRecord


SCIENTIFIC_STRINGS = (
    "pH 6.5–8.5",
    "Dissolved oxygen < 5 mg/L",
    "NO₃⁻ concentration: 18.5 mg/L",
    "Temperature: 27.4 °C",
    "Chlorophyll-a: 12 µg/L",
)


def test_stable_document_id_generation(tmp_path: Path) -> None:
    source = tmp_path / "Marine Water Quality Report.PDF"
    source.write_bytes(b"stable scientific source")

    first = create_document_id(source)
    second = create_document_id(source)

    assert first == second
    assert first.startswith("marine-water-quality-report-")
    assert len(first.rsplit("-", 1)[1]) == 8


@pytest.mark.parametrize("scientific_text", SCIENTIFIC_STRINGS)
def test_scientific_symbols_and_units_survive_cleaning(scientific_text: str) -> None:
    noisy = f"\x00  {scientific_text}  \r\n"
    assert clean_text(noisy) == scientific_text


def test_document_record_rejects_empty_text() -> None:
    with pytest.raises(ValidationError, match="must not be empty"):
        DocumentRecord(
            document_id="notes-a1b2c3d4",
            filename="notes.txt",
            file_type="txt",
            source_path="notes.txt",
            record_index=0,
            text="  \n ",
        )

