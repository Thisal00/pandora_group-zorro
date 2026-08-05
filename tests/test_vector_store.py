from collections.abc import Sequence

import pytest

from src.models import Chunk
from src.vector_store import ChromaVectorStore


class FakeEmbedder:
    """Deterministic embedder for fast offline unit tests."""

    model_name = "fake-test-embedder"

    @staticmethod
    def _embed(text: str) -> list[float]:
        lowered = text.lower()

        water_terms = {
            "oxygen",
            "reef",
            "algae",
            "water",
            "nutrient",
        }

        if any(term in lowered for term in water_terms):
            return [1.0, 0.0]

        return [0.0, 1.0]

    def embed_documents(
        self,
        texts: Sequence[str],
    ) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


def create_test_chunks() -> list[Chunk]:
    return [
        Chunk(
            id="water-chunk",
            document_id="reef_report.txt",
            text=(
                "Dissolved oxygen near the eastern reef declined "
                "during the algae bloom."
            ),
            metadata={
                "document_name": "reef_report.txt",
                "file_type": "txt",
                "line_start": "3",
                "line_end": "4",
            },
        ),
        Chunk(
            id="unrelated-chunk",
            document_id="transport_report.txt",
            text=(
                "Cargo transport schedules were updated for "
                "the northern settlement."
            ),
            metadata={
                "document_name": "transport_report.txt",
                "file_type": "txt",
            },
        ),
    ]


def test_chunks_are_stored(tmp_path) -> None:
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="storage_test",
        embedder=FakeEmbedder(),
    )

    added = store.add_chunks(create_test_chunks())

    assert added == 2
    assert store.count() == 2


def test_semantic_search_returns_relevant_chunk(tmp_path) -> None:
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="search_test",
        embedder=FakeEmbedder(),
    )

    store.add_chunks(create_test_chunks())

    results = store.search(
        "Why did oxygen decline near the reef?",
        top_k=2,
    )

    assert len(results) == 2
    assert results[0].chunk.id == "water-chunk"
    assert "Dissolved oxygen" in results[0].chunk.text
    assert results[0].chunk.metadata["document_name"] == "reef_report.txt"
    assert results[0].score > results[1].score


def test_upsert_does_not_duplicate_chunks(tmp_path) -> None:
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="upsert_test",
        embedder=FakeEmbedder(),
    )

    chunks = create_test_chunks()

    store.add_chunks(chunks)
    store.add_chunks(chunks)

    assert store.count() == 2


def test_database_is_persistent(tmp_path) -> None:
    database_path = tmp_path / "persistent_chroma"

    first_store = ChromaVectorStore(
        persist_directory=database_path,
        collection_name="persistence_test",
        embedder=FakeEmbedder(),
    )
    first_store.add_chunks(create_test_chunks())

    second_store = ChromaVectorStore(
        persist_directory=database_path,
        collection_name="persistence_test",
        embedder=FakeEmbedder(),
    )

    assert second_store.count() == 2


def test_empty_collection_returns_no_results(tmp_path) -> None:
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="empty_test",
        embedder=FakeEmbedder(),
    )

    assert store.search("oxygen decline") == []


def test_empty_query_is_rejected(tmp_path) -> None:
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="validation_test",
        embedder=FakeEmbedder(),
    )

    with pytest.raises(ValueError, match="cannot be empty"):
        store.search("   ")


def test_invalid_top_k_is_rejected(tmp_path) -> None:
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="top_k_test",
        embedder=FakeEmbedder(),
    )

    with pytest.raises(ValueError, match="greater than zero"):
        store.search("oxygen", top_k=0)