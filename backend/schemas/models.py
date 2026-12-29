from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator

Language = Literal["en", "fa"]
Mode = Literal["student", "teacher"]
ErrorType = Literal["grammar", "spelling", "vocabulary", "structure", "coherence"]
LLMProviderName = Literal["openai", "gapgpt"]


class CorrectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=3000)
    language: Language
    native_language: Language
    mode: Mode = "student"

    @field_validator("text")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    texts: list[str] = Field(min_length=1, max_length=10)
    language: Language
    native_language: Language
    mode: Mode = "student"

    @field_validator("texts")
    @classmethod
    def validate_texts(cls, values: list[str]) -> list[str]:
        for value in values:
            if len(value) > 3000:
                raise ValueError("each text must contain at most 3000 characters")
            if not value.strip():
                raise ValueError("texts must not contain blank values")
        return values


class ErrorItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original: str = Field(max_length=200)
    suggestion: str = Field(max_length=200)
    error_type: ErrorType
    explanation: str = Field(max_length=200)


class Scores(BaseModel):
    grammar_score: int = Field(ge=0, le=100)
    vocabulary_score: int = Field(ge=0, le=100)
    structure_score: int = Field(ge=0, le=100)
    coherence_score: int = Field(ge=0, le=100)
    overall_score: int = Field(ge=0, le=100)


class CorrectResult(BaseModel):
    errors: list[ErrorItem]
    scores: Scores
    feedback: str


class CorrectResponse(CorrectResult):
    correlation_id: UUID
    archive_id: int


class BatchResult(CorrectResult):
    index: int


class BatchResponse(BaseModel):
    results: list[BatchResult]
    correlation_id: UUID


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    correlation_id: UUID


class StoredSubmission(BaseModel):
    id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    llm_provider: LLMProviderName
    llm_api_key: str = Field(default="", max_length=4096)
    llm_model: str = Field(min_length=1, max_length=200)
    llm_base_url: AnyHttpUrl
    ui_language: Language
    native_language: Language

    @field_validator("llm_model")
    @classmethod
    def validate_model(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("llm_model must not be blank")
        return value.strip()


class SettingsResponse(BaseModel):
    llm_provider: LLMProviderName
    llm_api_key: str
    llm_model: str
    llm_base_url: AnyHttpUrl
    ui_language: Language
    native_language: Language


class ConnectionTestResponse(BaseModel):
    ok: bool
    error: Optional[str] = None


class CorrectTextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=3000)
    language: Language
    archive_id: Optional[int] = None


class CorrectTextResponse(BaseModel):
    corrected_text: str = Field(min_length=1, max_length=6000)
    correlation_id: UUID
    archive_id: int


class ExportTextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    corrected_text: str = Field(min_length=1, max_length=6000)


class ArchiveSummary(BaseModel):
    id: int
    preview: str
    language: Language
    native_language: Language
    mode: Mode
    overall_score: Optional[int]
    has_correction: bool
    created_at: datetime
    updated_at: datetime


class ArchiveDetail(BaseModel):
    id: int
    source_text: str
    corrected_text: Optional[str]
    language: Language
    native_language: Language
    mode: Mode
    analysis: Optional[CorrectResult]
    created_at: datetime
    updated_at: datetime

