"""Generated-fixture tests for each supported loader."""

from pathlib import Path

import fitz
import pytest
from docx import Document

from src.loaders import CSVLoader, DOCXLoader, EmptyDocumentError, PDFLoader, TXTLoader


def test_pdf_page_numbers_remain_one_based(tmp_path: Path) -> None:
    source = tmp_path / "thresholds.pdf"
    document = fitz.open()
    first_page = document.new_page()
    first_page.insert_text((72, 72), "Water quality threshold pH 7.2 mg/L")
    second_page = document.new_page()
    second_page.insert_text((72, 72), "Dissolved oxygen threshold 4.1 mg/L")
    document.save(source)
    document.close()

    records = PDFLoader().load(source)

    assert [record.page_number for record in records] == [1, 2]
    assert all(record.metadata["total_pages"] == 2 for record in records)


def test_txt_content_and_paragraphs_are_preserved(tmp_path: Path) -> None:
    source = tmp_path / "observations.txt"
    content = "pH 6.5–8.5\n\nNO₃⁻ concentration: 18.5 mg/L"
    source.write_text(content, encoding="utf-8")

    records = TXTLoader().load(source)

    assert len(records) == 1
    assert records[0].text == content
    assert records[0].metadata["detected_encoding"] == "utf-8"


def test_txt_utf8_bom_is_detected_without_leaking_into_text(tmp_path: Path) -> None:
    source = tmp_path / "bom-notes.txt"
    source.write_text("Temperature: 27.4 °C", encoding="utf-8-sig")

    record = TXTLoader().load(source)[0]

    assert record.text == "Temperature: 27.4 °C"
    assert record.metadata["detected_encoding"] == "utf-8-sig"


def test_csv_row_numbers_missing_values_and_identifiers(tmp_path: Path) -> None:
    source = tmp_path / "monitoring.csv"
    source.write_text(
        "site_id,date,pH,nitrate\n001,2026-07-10,7.2,18.5\n002,2026-07-11,,\n",
        encoding="utf-8",
    )

    records = CSVLoader().load(source)

    assert [record.row_number for record in records] == [2, 3]
    assert "site_id: 001" in records[0].text
    assert "pH: Not provided" in records[1].text
    assert "nitrate: Not provided" in records[1].text
    assert records[0].metadata["missing_value_counts"] == {"site_id": 0, "date": 0, "pH": 1, "nitrate": 1}


def test_docx_heading_association_and_table_extraction(tmp_path: Path) -> None:
    source = tmp_path / "guide.docx"
    document = Document()
    document.add_heading("Water Quality", level=1)
    document.add_paragraph("Dissolved oxygen < 5 mg/L", style="List Bullet")
    table = document.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Parameter"
    table.rows[0].cells[1].text = "Value"
    table.rows[1].cells[0].text = "Turbidity"
    table.rows[1].cells[1].text = "3 NTU"
    document.add_heading("Algae", level=2)
    document.add_paragraph("Chlorophyll-a: 12 µg/L")
    document.save(source)

    records = DOCXLoader().load(source)

    assert [record.section_title for record in records] == ["Water Quality", "Algae"]
    assert "- Dissolved oxygen < 5 mg/L" in records[0].text
    assert "Parameter | Value" in records[0].text
    assert "Turbidity | 3 NTU" in records[0].text
    assert "Chlorophyll-a: 12 µg/L" in records[1].text


def test_empty_txt_file_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "empty.txt"
    source.write_text("\x00 \r\n\r\n", encoding="utf-8")

    with pytest.raises(EmptyDocumentError, match="empty"):
        TXTLoader().load(source)
