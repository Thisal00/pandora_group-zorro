"""Normalized document record schema."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentRecord(BaseModel):
    """A source-faithful unit emitted by any supported document loader."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    file_type: str = Field(min_length=1)
    source_path: str = Field(min_length=1)
    record_index: int = Field(ge=0)
    text: str = Field(min_length=1)
    page_number: int | None = Field(default=None, ge=1)
    section_title: str | None = None
    row_number: int | None = Field(default=None, ge=1)
    metadata: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)

    @field_validator("text")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        """Reject records whose text contains only whitespace."""

        if not value.strip():
            raise ValueError("record text must not be empty")
        return value

