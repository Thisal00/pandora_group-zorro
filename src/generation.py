from __future__ import annotations

import os
from typing import Protocol

from dotenv import load_dotenv
from ollama import Client, ResponseError

from .models import GeneratedResponse, RetrievalResult
from .verification import assess_evidence, verify_answer


load_dotenv()


REFUSAL = (
    "The available Pandora knowledge base does not contain "
    "sufficient evidence to answer this question."
)

GENERATION_UNAVAILABLE = (
    "The answer generation service is currently unavailable."
)

SYSTEM_PROMPT = """You are the Pandora Knowledge Guardian.

Answer only from the supplied evidence.

Rules:
1. Do not use outside knowledge.
2. Do not invent details.
3. Cite every factual claim using [Source 1], [Source 2], and so on.
4. Use only source numbers that appear in the supplied evidence.
5. Place citations directly after the claims they support.
6. If the evidence does not support the answer, respond exactly with:
The available Pandora knowledge base does not contain sufficient evidence to answer this question.
7. Keep the answer concise and directly address the question.
"""


class ChatModel(Protocol):
    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        ...


class OllamaChatModel:
    """Adapter for the direct Ollama Cloud API."""

    def __init__(
        self,
        model: str | None = None,
        host: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.model = model or os.getenv(
            "OLLAMA_MODEL",
            "gemma4:31b-cloud",
        )

        self.host = host or os.getenv(
            "OLLAMA_HOST",
            "https://ollama.com",
        )

        self.api_key = api_key or os.getenv("OLLAMA_API_KEY")

        if not self.api_key:
            raise RuntimeError(
                "OLLAMA_API_KEY is missing. "
                "Add it to the repository's .env file."
            )

        self.client = Client(
            host=self.host,
            headers={
                "Authorization": f"Bearer {self.api_key}",
            },
        )

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        try:
            response = self.client.chat(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt,
                    },
                    {
                        "role": "user",
                        "content": user_prompt,
                    },
                ],
                options={
                    "temperature": 0.1,
                },
            )

        except ResponseError as error:
            message = getattr(error, "error", str(error))

            raise RuntimeError(
                f"Ollama Cloud rejected the request: {message}"
            ) from error

        except Exception as error:
            raise RuntimeError(
                "Could not connect to Ollama Cloud. Check the API key, "
                "internet connection, OLLAMA_HOST, and model name "
                f"'{self.model}'. Original error: {error}"
            ) from error

        content = response.message.content.strip()

        if not content:
            raise RuntimeError(
                "Ollama Cloud returned an empty response."
            )

        return content


def _source_location(result: RetrievalResult) -> str:
    metadata = result.chunk.metadata
    parts: list[str] = []

    page_number = metadata.get("page_number")
    if page_number is not None:
        parts.append(f"page {page_number}")

    section_title = metadata.get("section_title")
    if section_title:
        parts.append(f"section {section_title}")

    row_start = metadata.get("row_start")
    if row_start is not None:
        row_end = metadata.get("row_end", row_start)
        parts.append(f"rows {row_start}-{row_end}")

    line_start = metadata.get("line_start")
    if line_start is not None:
        line_end = metadata.get("line_end", line_start)
        parts.append(f"lines {line_start}-{line_end}")

    return ", ".join(parts) or "location unavailable"


def build_evidence_prompt(
    query: str,
    evidence: list[RetrievalResult],
) -> str:
    sources: list[str] = []

    for index, result in enumerate(evidence, start=1):
        metadata = result.chunk.metadata

        document_name = metadata.get(
            "document_name",
            result.chunk.document_id,
        )

        source = "\n".join(
            [
                f"[Source {index}]",
                f"Document: {document_name}",
                f"Location: {_source_location(result)}",
                f"Excerpt: {result.chunk.text.strip()}",
            ]
        )

        sources.append(source)

    return (
        f"Question:\n{query.strip()}\n\n"
        "Evidence:\n\n"
        + "\n\n".join(sources)
    )


def _citation_ids(
    answer: str,
    evidence: list[RetrievalResult],
) -> list[str]:
    verification = verify_answer(answer, evidence)

    if not verification.valid:
        return []

    seen: set[str] = set()
    citations: list[str] = []

    for number in verification.citation_numbers:
        evidence_index = number - 1

        if evidence_index < 0 or evidence_index >= len(evidence):
            continue

        chunk_id = evidence[evidence_index].chunk.id

        if chunk_id not in seen:
            seen.add(chunk_id)
            citations.append(chunk_id)

    return citations


def _extractive_fallback(
    evidence: list[RetrievalResult],
) -> str:
    """Create a cited extractive answer when no LLM is provided."""

    selected = evidence[:2]

    sentences = [
        f"{result.chunk.text.strip()} [Source {index}]"
        for index, result in enumerate(selected, start=1)
    ]

    return " ".join(sentences)


def generate_answer(
    query: str,
    evidence: list[RetrievalResult],
    chat_model: ChatModel | None = None,
    max_sources: int = 6,
    retry_once: bool = True,
    debug: bool = False,
) -> GeneratedResponse:
    if not evidence:
        return GeneratedResponse(
            answer=REFUSAL,
            citations=[],
            refused=True,
            confidence=0.0,
            verified=True,
        )

    selected = evidence[:max_sources]

    assessment = assess_evidence(
        query,
        selected,
        max_chunks=len(selected),
    )

    if debug:
        print("\n--- EVIDENCE ASSESSMENT ---")
        print(f"Sufficient: {assessment.sufficient}")
        print(f"Confidence: {assessment.confidence:.3f}")
        print(f"Coverage: {assessment.query_coverage:.3f}")
        print(f"Matched terms: {assessment.matched_terms}")
        print(f"Reason: {assessment.reason}")
        print("--- END EVIDENCE ASSESSMENT ---\n")

    if not assessment.sufficient:
        return GeneratedResponse(
            answer=REFUSAL,
            citations=[],
            refused=True,
            confidence=assessment.confidence,
            verified=True,
        )

    prompt = build_evidence_prompt(query, selected)

    try:
        answer = (
            chat_model.complete(SYSTEM_PROMPT, prompt)
            if chat_model is not None
            else _extractive_fallback(selected)
        )

    except RuntimeError as error:
        if debug:
            print(f"\nGeneration error: {error}\n")

        return GeneratedResponse(
            answer=GENERATION_UNAVAILABLE,
            citations=[],
            refused=True,
            confidence=assessment.confidence,
            verified=False,
        )

    verification = verify_answer(answer, selected)

    if debug:
        print("\n--- FIRST MODEL ANSWER ---")
        print(answer)
        print(f"Verification valid: {verification.valid}")
        print(
            "Citation numbers: "
            f"{verification.citation_numbers}"
        )
        print("--- END FIRST MODEL ANSWER ---\n")

    if (
        not verification.valid
        and chat_model is not None
        and retry_once
        and answer.strip() != REFUSAL
    ):
        correction_prompt = (
            prompt
            + "\n\nPrevious answer:\n"
            + answer
            + "\n\nThe previous answer failed citation verification. "
            "Generate a corrected answer. Every factual sentence must "
            "contain at least one citation in the exact format "
            "[Source 1], [Source 2], and so on. Use only source numbers "
            "provided in the evidence. Do not include an uncited "
            "introduction or conclusion."
        )

        try:
            answer = chat_model.complete(
                SYSTEM_PROMPT,
                correction_prompt,
            )

        except RuntimeError as error:
            if debug:
                print(f"\nGeneration retry error: {error}\n")

            return GeneratedResponse(
                answer=GENERATION_UNAVAILABLE,
                citations=[],
                refused=True,
                confidence=assessment.confidence,
                verified=False,
            )

        verification = verify_answer(answer, selected)

        if debug:
            print("\n--- RETRIED MODEL ANSWER ---")
            print(answer)
            print(f"Verification valid: {verification.valid}")
            print(
                "Citation numbers: "
                f"{verification.citation_numbers}"
            )
            print("--- END RETRIED MODEL ANSWER ---\n")

    if answer.strip() == REFUSAL:
        return GeneratedResponse(
            answer=REFUSAL,
            citations=[],
            refused=True,
            confidence=assessment.confidence,
            verified=True,
        )

    if not verification.valid:
        return GeneratedResponse(
            answer=REFUSAL,
            citations=[],
            refused=True,
            confidence=assessment.confidence,
            verified=False,
        )

    return GeneratedResponse(
        answer=answer,
        citations=_citation_ids(answer, selected),
        refused=False,
        confidence=assessment.confidence,
        verified=True,
    )