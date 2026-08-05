import pytest

from src.bm25_store import BM25Store
from src.models import Chunk


def create_chunks() -> list[Chunk]:
    return [
        Chunk(
            id="incident",
            document_id="water_report.pdf",
            text=(
                "Incident PX-17 recorded elevated ammonia "
                "near the eastern reef."
            ),
        ),
        Chunk(
            id="migration",
            document_id="species_report.pdf",
            text=(
                "Tulkun migration routes cross the southern "
                "ocean corridor."
            ),
        ),
        Chunk(
            id="plants",
            document_id="flora_report.pdf",
            text=(
                "Medicinal plants grow in the western forest."
            ),
        ),
        Chunk(
            id="settlement",
            document_id="community_report.pdf",
            text=(
                "Community councils coordinate settlement "
                "resource planning."
            ),
        ),
    ]


def test_bm25_returns_exact_incident_code_first() -> None:
    store = BM25Store()
    store.index(create_chunks())

    results = store.search(
        "What happened in incident PX-17?",
        top_k=3,
    )

    assert results
    assert results[0].chunk.id == "incident"


def test_empty_bm25_index_returns_no_results() -> None:
    store = BM25Store()

    assert store.search("water contamination") == []


def test_bm25_rejects_invalid_top_k() -> None:
    store = BM25Store()
    store.index(create_chunks())

    with pytest.raises(
        ValueError,
        match="greater than zero",
    ):
        store.search("PX-17", top_k=0)