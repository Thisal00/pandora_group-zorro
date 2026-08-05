from __future__ import annotations

from .models import GeneratedResponse, RetrievalResult
from .verification import has_grounding


REFUSAL = "I do not have enough information in the provided documents to answer that."


def generate_answer(query: str, evidence: list[RetrievalResult]) -> GeneratedResponse:
    if not has_grounding(query, evidence):
        return GeneratedResponse(answer=REFUSAL, citations=[], refused=True)

    selected = evidence[:3]
    citations = [result.chunk.id for result in selected]
    context = " ".join(result.chunk.text for result in selected)
    answer = f"Based on the retrieved documents: {context}"
    return GeneratedResponse(answer=answer, citations=citations)

