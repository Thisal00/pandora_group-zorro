from __future__ import annotations

import argparse
from pathlib import Path

from src.chunking import chunk_documents
from src.formatting import format_response
from src.generation import generate_answer
from src.ingestion import load_documents
from src.retrieval import HybridRetriever


def build_retriever(data_dir: Path) -> HybridRetriever:
    documents = load_documents(data_dir)
    chunks = chunk_documents(documents)
    retriever = HybridRetriever()
    retriever.index(chunks)
    return retriever


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask a question over local Pandora RAG data.")
    parser.add_argument("query", help="Question to answer")
    parser.add_argument("--data-dir", default="data", help="Directory containing .txt and .md files")
    parser.add_argument("--top-k", type=int, default=4, help="Number of chunks to retrieve")
    args = parser.parse_args()

    retriever = build_retriever(Path(args.data_dir))
    evidence = retriever.search(args.query, top_k=args.top_k)
    response = generate_answer(args.query, evidence)
    print(format_response(response))


if __name__ == "__main__":
    main()

