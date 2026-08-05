from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.chunking import chunk_source_blocks
from src.generation import OllamaChatModel, generate_answer
from src.ingestion import extract_path
from src.retrieval import HybridRetriever
from src.vector_store import ChromaVectorStore
from src.verification import assess_evidence


def print_sources(evidence) -> None:
    for index, result in enumerate(evidence, start=1):
        metadata = result.chunk.metadata
        location_parts: list[str] = []

        if metadata.get("page_number"):
            location_parts.append(f"page {metadata['page_number']}")
        if metadata.get("section_title"):
            location_parts.append(f"section {metadata['section_title']}")
        if metadata.get("row_start"):
            location_parts.append(
                f"rows {metadata['row_start']}-{metadata.get('row_end', metadata['row_start'])}"
            )
        if metadata.get("line_start"):
            location_parts.append(
                f"lines {metadata['line_start']}-{metadata.get('line_end', metadata['line_start'])}"
            )

        print("\n" + "-" * 78)
        print(f"Source {index}")
        print(f"Document: {metadata.get('document_name', result.chunk.document_id)}")
        print(f"Location: {', '.join(location_parts) or 'unavailable'}")
        print(f"Fused rank score: {result.score:.3f}")
        print(f"Excerpt: {result.chunk.text[:700]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the complete Pandora RAG pipeline.")
    parser.add_argument("query", help="Question to ask the Pandora knowledge base")
    parser.add_argument(
        "--document",
        default="data/knowledge_base/Pandora_RAG_Knowledge_2026.pdf",
        help="PDF, DOCX, TXT, or CSV knowledge-base document",
    )
    parser.add_argument("--model", default="gemma3:4b", help="Installed Ollama model")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--extractive",
        action="store_true",
        help="Skip Ollama and return a citation-safe extractive answer",
    )
    args = parser.parse_args()

    document_path = Path(args.document)
    blocks = extract_path(document_path)
    chunks = chunk_source_blocks(blocks, chunk_size=500, overlap=75)

    vector_store = ChromaVectorStore(
        persist_directory="chroma_db",
        collection_name="pandora_complete_rag",
    )
    retriever = HybridRetriever(vector_store=vector_store)
    retriever.index(chunks)

    evidence = retriever.search(args.query, top_k=args.top_k)
    assessment = assess_evidence(args.query, evidence)
    chat_model = None if args.extractive else OllamaChatModel(model=args.model)
    response = generate_answer(args.query, evidence, chat_model=chat_model)

    print("\nPANDORA KNOWLEDGE GUARDIAN")
    print("=" * 78)
    print(f"Question: {args.query}")
    print(f"Document blocks: {len(blocks)}")
    print(f"Indexed chunks: {len(chunks)}")
    print(f"Evidence sufficient: {assessment.sufficient}")
    print(f"Evidence confidence: {response.confidence:.2f}")
    print(f"Answer verified: {response.verified}")
    print("\nAnswer:\n")
    print(response.answer)
    print("\nRetrieved evidence:")
    print_sources(evidence)


if __name__ == "__main__":
    main()
