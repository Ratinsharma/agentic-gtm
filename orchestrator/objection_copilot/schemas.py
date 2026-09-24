"""Schemas for the approved-card Objection Copilot."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Channel = Literal["spoken", "written", "both"]
Role = Literal["provider", "deployer", "unknown"]


class ObjectionContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    market: str = Field(default="IE", min_length=2, max_length=2)
    role: Role = "unknown"
    persona: str = Field(default="", max_length=80)
    offering: str = Field(default="", max_length=500)
    desired_next_step: str = Field(default="", max_length=120)

    @field_validator("market")
    @classmethod
    def uppercase_market(cls, value: str) -> str:
        return value.upper()


class ObjectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=2000)
    channel: Channel = "both"
    objection_id: str | None = Field(default=None, max_length=8)

    @field_validator("text")
    @classmethod
    def reject_control_characters(cls, value: str) -> str:
        if any(ord(char) < 32 and char not in "\n\t" for char in value):
            raise ValueError("objection text contains unsupported control characters")
        return value.strip()


class ObjectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objection: ObjectionInput
    context: ObjectionContext = Field(default_factory=ObjectionContext)


class SourceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str
    title: str
    url: str
    as_of: str
    counsel_status: Literal["pending", "approved"] = "pending"


class Classification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objection_id: str
    category: str
    confidence: float = Field(ge=0.0, le=1.0)
    match_method: Literal["requested", "keywords", "clarify"]


class CopilotResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    spoken: str
    written: str
    discovery_question: str
    next_step: str
    crm_note: str


class QualityResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publishable_for_review: bool
    counsel_status: Literal["pending", "approved"]
    blocking_reasons: list[str] = Field(default_factory=list)
    response_source: Literal["approved_card"] = "approved_card"


class ObjectionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    status: Literal["ready_for_ae_review", "needs_human_review"]
    classification: Classification
    response: CopilotResponse
    sources: list[SourceReference]
    legal_notice: str
    knowledge_version: str
    quality: QualityResult
    feedback_url: str


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: int = Field(ge=1, le=5)
    helpful: bool
    used_response: Channel = "both"
    next_step: Literal["scheduled", "not_scheduled", "lost", "unknown"] = "unknown"
    issues: list[str] = Field(default_factory=list, max_length=10)
    comment: str = Field(default="", max_length=2000)


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    request_id: str | None = None
