from src.models import Chunk
from src.retrieval import HybridRetriever


def test_hybrid_retriever_returns_relevant_chunk_first():
    chunks = [
        Chunk(id="a#0", document_id="a", text="Pandora uses hybrid retrieval for grounded answers."),
        Chunk(id="b#0", document_id="b", text="Cooking pasta requires salted water."),
    ]
    retriever = HybridRetriever()
    retriever.index(chunks)

    results = retriever.search("How does Pandora retrieval work?", top_k=1)

    assert results[0].chunk.id == "a#0"

