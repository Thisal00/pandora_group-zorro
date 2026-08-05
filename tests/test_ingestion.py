from src.chunking import chunk_documents, chunk_text
from src.ingestion import load_documents


def test_load_documents_reads_supported_files(tmp_path):
    (tmp_path / "guide.md").write_text("# Guide\nPandora is a RAG demo.", encoding="utf-8")
    (tmp_path / "ignore.csv").write_text("nope", encoding="utf-8")

    documents = load_documents(tmp_path)

    assert len(documents) == 1
    assert documents[0].id == "guide.md"
    assert "Pandora" in documents[0].text


def test_chunk_documents_preserves_document_metadata():
    documents = load_documents_from_text("doc.txt", "alpha beta gamma delta")

    chunks = chunk_documents(documents, chunk_size=10, overlap=2)

    assert chunks
    assert chunks[0].document_id == "doc.txt"
    assert chunks[0].metadata["source"] == "memory"


def test_chunk_text_rejects_invalid_overlap():
    try:
        chunk_text("text", chunk_size=10, overlap=10)
    except ValueError as error:
        assert "overlap" in str(error)
    else:
        raise AssertionError("Expected ValueError")


def load_documents_from_text(document_id, text):
    from src.models import Document

    return [Document(id=document_id, text=text, metadata={"source": "memory"})]

