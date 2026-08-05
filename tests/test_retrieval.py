import pytest

from src.models import Chunk, RetrievalResult
from src.retrieval import (
    HybridRetriever,
    reciprocal_rank_fusion,
)


class StubIndex:
    def __init__(
        self,
        results: list[RetrievalResult],
    ) -> None:
        self.results = results
        self.indexed_chunks: list[Chunk] = []

    def index(self, chunks: list[Chunk]) -> None:
        self.indexed_chunks = list(chunks)

    def search(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[RetrievalResult]:
        return self.results[:top_k]


def make_result(
    chunk_id: str,
    text: str = "evidence",
) -> RetrievalResult:
    return RetrievalResult(
        chunk=Chunk(
            id=chunk_id,
            document_id="report.pdf",
            text=text,
        ),
        score=1.0,
    )


def test_hybrid_retriever_returns_relevant_chunk_first() -> None:
    chunks = [
        Chunk(
            id="a#0",
            document_id="a",
            text=(
                "Pandora uses hybrid retrieval "
                "for grounded answers."
            ),
        ),
        Chunk(
            id="b#0",
            document_id="b",
            text=(
                "Cooking pasta requires salted water."
            ),
        ),
    ]

    retriever = HybridRetriever()
    retriever.index(chunks)

    results = retriever.search(
        "How does Pandora retrieval work?",
        top_k=1,
    )

    assert results[0].chunk.id == "a#0"


def test_rrf_rewards_retriever_agreement() -> None:
    bm25_results = [
        make_result("exact"),
        make_result("shared"),
    ]

    vector_results = [
        make_result("semantic"),
        make_result("shared"),
    ]

    fused = reciprocal_rank_fusion(
        [bm25_results, vector_results],
        top_k=3,
        rrf_k=60,
    )

    assert fused[0].chunk.id == "shared"
    assert fused[0].score == pytest.approx(1.0)


def test_hybrid_retriever_accepts_injected_indexes() -> None:
    bm25 = StubIndex(
        [
            make_result("chemical-code"),
            make_result("shared"),
        ]
    )

    vectors = StubIndex(
        [
            make_result("shared"),
            make_result("semantic"),
        ]
    )

    retriever = HybridRetriever(
        bm25_store=bm25,
        vector_store=vectors,
    )

    chunks = [
        result.chunk
        for result in bm25.results
    ]

    retriever.index(chunks)

    results = retriever.search(
        "PX-17 contamination",
        top_k=3,
    )

    assert bm25.indexed_chunks == chunks
    assert vectors.indexed_chunks == chunks
    assert results[0].chunk.id == "shared"


def test_empty_query_is_rejected() -> None:
    retriever = HybridRetriever()

    with pytest.raises(
        ValueError,
        match="cannot be empty",
    ):
        retriever.search("   ")