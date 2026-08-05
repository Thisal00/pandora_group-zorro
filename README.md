# Pandora RAG

A compact reference implementation for retrieval-augmented generation over local documents.

## Structure

- `src/ingestion.py` loads plain text and Markdown files.
- `src/chunking.py` splits documents into overlapping chunks.
- `src/bm25_store.py` provides lexical retrieval.
- `src/vector_store.py` provides a simple in-memory vector store and leaves room for Chroma-backed persistence.
- `src/retrieval.py` combines retrieval signals and produces cited context.
- `src/generation.py` creates grounded answers and refuses unsupported questions.
- `src/verification.py` checks that answers are backed by retrieved context.
- `src/formatting.py` renders answers with citations.

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
python app.py "What is Pandora?"
```

Put `.txt` or `.md` files in `data/` before running the demo application.

