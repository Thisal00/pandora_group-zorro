from __future__ import annotations

import io
import re
from pathlib import Path

from src.models import Document, SourceBlock


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv"}


def clean_text(text: str) -> str:
    """Normalize extracted text while preserving paragraph boundaries."""
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf(file_name: str, content: bytes) -> list[SourceBlock]:
    import fitz
    
    blocks: list[SourceBlock] = []
    
    with fitz.open(stream=content, filetype="pdf") as document:
        for page_index, page in enumerate(document):
            text = clean_text(page.get_text("text"))

            if not text:
                continue

            blocks.append(
                SourceBlock(
                    document_name=file_name,
                    file_type="pdf",
                    page_number=page_index + 1,
                    text=text,
                )
            )

    return blocks


def extract_docx(file_name: str, content: bytes) -> list[SourceBlock]:
    from docx import Document
    
    document = Document(io.BytesIO(content))

    blocks: list[SourceBlock] = []
    current_section: str | None = None

    for paragraph in document.paragraphs:
        text = clean_text(paragraph.text)

        if not text:
            continue

        style_name = paragraph.style.name.lower() if paragraph.style else ""

        if style_name.startswith("heading"):
            current_section = text
            continue

        blocks.append(
            SourceBlock(
                document_name=file_name,
                file_type="docx",
                section_title=current_section,
                text=text,
            )
        )

    return blocks


def extract_txt(file_name: str, content: bytes) -> list[SourceBlock]:
    try:
        decoded = content.decode("utf-8")
    except UnicodeDecodeError:
        decoded = content.decode("latin-1")

    lines = decoded.splitlines()
    blocks: list[SourceBlock] = []

    paragraph_lines: list[str] = []
    paragraph_start = 1

    def save_paragraph(end_line: int) -> None:
        nonlocal paragraph_lines, paragraph_start

        text = clean_text("\n".join(paragraph_lines))

        if text:
            blocks.append(
                SourceBlock(
                    document_name=file_name,
                    file_type="txt",
                    line_start=paragraph_start,
                    line_end=end_line,
                    text=text,
                )
            )

        paragraph_lines = []

    for line_number, line in enumerate(lines, start=1):
        if line.strip():
            if not paragraph_lines:
                paragraph_start = line_number

            paragraph_lines.append(line)
        elif paragraph_lines:
            save_paragraph(line_number - 1)

    if paragraph_lines:
        save_paragraph(len(lines))

    return blocks


def extract_csv(
    file_name: str,
    content: bytes,
    rows_per_block: int = 25,
) -> list[SourceBlock]:
    import pandas as pd

    if rows_per_block <= 0:
        raise valueError("rows_per_block must be greater than zero")
    dataframe = pd.read_csv(io.BytesIO(content))

    blocks: list[SourceBlock] = []

    for start_index in range(0, len(dataframe), rows_per_block):
        end_index = min(start_index + rows_per_block, len(dataframe))
        row_group = dataframe.iloc[start_index:end_index]

        text = clean_text(row_group.to_csv(index=False))

        blocks.append(
            SourceBlock(
                document_name=file_name,
                file_type="csv",
                row_start=start_index + 1,
                row_end=end_index,
                text=text,
            )
        )

    return blocks


def extract_file(file_name: str, content: bytes) -> list[SourceBlock]:
    extension = Path(file_name).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type: {extension}. "
            f"Supported types: {sorted(SUPPORTED_EXTENSIONS)}"
        )

    extractor_map = {
        ".pdf": extract_pdf,
        ".docx": extract_docx,
        ".txt": extract_txt,
        ".csv": extract_csv,
    }

    return extractor_map[extension](file_name, content)


def extract_path(file_path: str | Path) -> list[SourceBlock]:
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File does not exist: {path}")

    return extract_file(path.name, path.read_bytes())

def load_documents(data_dir: str | Path) -> list[Document]:
    """Load all supported files as legacy Document objects."""
    root = Path(data_dir)

    if not root.exists():
        return []

    documents: list[Document] = []

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue

        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        for index, block in enumerate(extract_path(path)):
            metadata = {
                key: str(value)
                for key, value in block.to_dict().items()
                if key != "text" and value is not None
            }

            documents.append(
                Document(
                    id=f"{path.name}-{index}",
                    text=block.text,
                    metadata=metadata,
                )
            )

    return documents

if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Test Pandora file extraction")
    parser.add_argument("file", help="Path to a PDF, DOCX, TXT, or CSV file")
    args = parser.parse_args()

    extracted_blocks = extract_path(args.file)

    print(f"Extracted {len(extracted_blocks)} blocks")

    for block in extracted_blocks[:3]:
        output = block.to_dict()
        output["text"] = output["text"][:500]
        print(json.dumps(output, indent=2, ensure_ascii=False))