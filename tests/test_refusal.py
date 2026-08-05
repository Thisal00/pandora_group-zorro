from src.generation import REFUSAL, generate_answer
from src.models import Chunk, RetrievalResult


def test_generate_answer_refuses_without_evidence():
    response = generate_answer("What is the deployment process?", [])

    assert response.refused is True
    assert response.answer == REFUSAL


def test_generate_answer_uses_citations_when_grounded():
    evidence = [
        RetrievalResult(
            chunk=Chunk(id="doc#0", document_id="doc", text="Pandora deployment uses a staged rollout."),
            score=1.0,
        )
    ]

    response = generate_answer("How does Pandora deployment work?", evidence)

    assert response.refused is False
    assert response.citations == ["doc#0"]

