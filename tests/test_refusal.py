from src.generation import REFUSAL, generate_answer
from src.models import Chunk, RetrievalResult
from src.verification import assess_evidence


def make_result(
    chunk_id: str,
    text: str,
    score: float = 1.0,
) -> RetrievalResult:
    return RetrievalResult(
        chunk=Chunk(
            id=chunk_id,
            document_id="pandora.pdf",
            text=text,
        ),
        score=score,
    )


def test_generate_answer_refuses_without_evidence() -> None:
    response = generate_answer(
        "What is the atmospheric pressure?",
        [],
    )

    assert response.refused is True
    assert response.answer == REFUSAL
    assert response.citations == []


def test_generate_answer_refuses_when_evidence_is_unrelated() -> None:
    evidence = [
        make_result(
            "flora#1",
            "Medicinal plants grow in the western forest.",
        )
    ]

    response = generate_answer(
        "What was the atmospheric pressure on 14 March 2049?",
        evidence,
    )

    assert response.refused is True
    assert response.answer == REFUSAL


def test_generate_answer_uses_citations_when_grounded() -> None:
    evidence = [
        make_result(
            "water#1",
            (
                "Dissolved oxygen near the eastern reef "
                "declined during the algae bloom."
            ),
        )
    ]

    response = generate_answer(
        "Why did oxygen decline near the eastern reef?",
        evidence,
    )

    assert response.refused is False
    assert response.citations == ["water#1"]


def test_assessment_reports_query_coverage() -> None:
    evidence = [
        make_result(
            "principles#1",
            (
                "Ecological principles require resource "
                "protection and restoration."
            ),
        )
    ]

    assessment = assess_evidence(
        (
            "What ecological principles guide resource "
            "protection?"
        ),
        evidence,
    )

    assert assessment.sufficient is True
    assert assessment.query_coverage >= 0.45
    assert assessment.supporting_chunks == 1
    assert "ecological" in assessment.matched_terms