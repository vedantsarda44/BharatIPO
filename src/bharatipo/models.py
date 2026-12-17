from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


Locale = Literal["en", "hi", "hinglish"]
Mode = Literal["semantic", "keyword"]
Outcome = Literal["answer", "localized_explanation", "related_evidence", "clarify", "abstain", "refused"]


class HistoryTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=400)
    topic: str = Field(min_length=1, max_length=80)
    evidence_ids: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("question")
    @classmethod
    def trim_question(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Question cannot be empty")
        return value


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=400)
    locale: Locale = "en"
    mode: Mode = "semantic"
    history: list[HistoryTurn] = Field(default_factory=list, max_length=4)

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        import unicodedata

        value = unicodedata.normalize("NFC", " ".join(value.split()))
        if not value or not any(ch.isalnum() for ch in value):
            raise ValueError("Enter a question with at least one letter or number")
        return value


class Citation(BaseModel):
    passage_id: str
    document_id: str
    title: str
    section: str
    printed_page: str | None = None
    pdf_page: int | None = None
    url: str


class AskAnswer(BaseModel):
    kind: Literal["direct_fact", "source_explanation"]
    text: str
    passage_ids: list[str] = Field(default_factory=list)


class Choice(BaseModel):
    id: str
    label: str


class Clarification(BaseModel):
    question: str
    choices: list[Choice]


class AskResponse(BaseModel):
    outcome: Outcome
    mode: Mode
    answer: AskAnswer | None = None
    localized_copy: dict | None = None
    facts: list[dict] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    related_passages: list[dict] = Field(default_factory=list)
    clarification: Clarification | None = None
    terms: list[str] = Field(default_factory=list)
    call_count: int = 0
    reason: str | None = None
