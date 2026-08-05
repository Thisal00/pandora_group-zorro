from __future__ import annotations

from pathlib import Path

from .models import Document


SUPPORTED_SUFFIXES = {".md", ".txt"}


def load_documents(data_dir: str | Path) -> list[Document]:
    root = Path(data_dir)
    if not root.exists():
        return []

    documents: list[Document] = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            text = path.read_text(encoding="utf-8").strip()
            if text:
                documents.append(
                    Document(
                        id=str(path.relative_to(root)),
                        text=text,
                        metadata={"source": str(path)},
                    )
                )
    return documents

