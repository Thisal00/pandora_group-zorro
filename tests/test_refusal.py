from src.generation import REFUSAL, generate_answer
from src.models import Chunk, RetrievalResult
from src.verification import assess_evidence, verify_answer


class FakeChatModel:
    def __init__(self, answers: list[str]) -> None:
        self.answers = list(answers)
        self.calls = 0

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        answer = self.answers[min(self.calls, len(self.answers) - 1)]
        self.calls += 1
        return answer


def result(chunk_id: str, text: str, score: float = 1.0) -> RetrievalResult:
    return RetrievalResult(
        chunk=Chunk(
            id=chunk_id,
            document_id="pandora.pdf",
            text=text,
            metadata={"document_name": "pandora.pdf", "page_number": "3"},
        ),
        score=score,
    )


def test_generate_answer_refuses_without_evidence() -> None:
    response = generate_answer("What is the deployment process?", [])
    assert response.refused is True
    assert response.answer == REFUSAL
    assert response.verified is True


def test_generate_answer_refuses_for_missing_date_evidence() -> None:
    evidence = [result("climate#1", "Western ocean weather patterns are monitored daily.")]
    response = generate_answer(
        "What was the atmospheric pressure on 14 March 2049 over the western ocean?",
        evidence,
    )
    assert response.refused is True
    assert response.answer == REFUSAL


def test_grounded_model_answer_maps_visible_citation_to_chunk_id() -> None:
    evidence = [
        result(
            "principles#1",
            "Ecological principles require resource protection and restoration.",
        )
    ]
    model = FakeChatModel([
        "Resource use requires protection or restoration [Source 1]."
    ])

    response = generate_answer(
        "What ecological principles guide resource protection?",
        evidence,
        chat_model=model,
    )

    assert response.refused is False
    assert response.citations == ["principles#1"]
    assert response.verified is True


def test_generation_retries_once_after_invalid_citation() -> None:
    evidence = [result("water#1", "Oxygen declined near the eastern reef.")]
    model = FakeChatModel([
        "Oxygen declined [Source 9].",
        "Oxygen declined near the eastern reef [Source 1].",
    ])

    response = generate_answer(
        "Where did oxygen decline?",
        evidence,
        chat_model=model,
    )

    assert model.calls == 2
    assert response.refused is False
    assert response.citations == ["water#1"]


def test_evidence_assessment_reports_coverage() -> None:
    evidence = [
        result(
            "principles#1",
            "Ecological principles guide resource protection and restoration.",
        )
    ]
    assessment = assess_evidence(
        "What ecological principles guide resource protection?",
        evidence,
    )
    assert assessment.sufficient is True
    assert assessment.query_coverage >= 0.45
    assert assessment.supporting_chunks == 1


def test_answer_verifier_rejects_unknown_source_number() -> None:
    evidence = [result("water#1", "Water quality is monitored daily.")]
    verification = verify_answer("Water is monitored [Source 2].", evidence)
    assert verification.valid is False
    assert verification.invalid_citation_numbers == (2,)
