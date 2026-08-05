from __future__ import annotations

from .models import GeneratedResponse


def format_response(response: GeneratedResponse) -> str:
    if response.refused:
        return response.answer
    citation_text = ", ".join(response.citations)
    return f"{response.answer}\n\nCitations: {citation_text}"

