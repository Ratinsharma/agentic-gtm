"""Schemas for the approved-card Objection Copilot.

Two naming rules are enforced here rather than left to convention:

1. ``match_score`` is a *ranking signal*, not a probability. The
   ``score_is_calibrated`` flag is ``False`` on every path the service can take, and
   the UI is expected to say so. Nothing in this product may render a hit count as a
   confidence percentage.
2. ``QualityResult`` is assembled by running checks against the actual card content
   in ``service._evaluate_quality``. It is never a constant.
"""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Channel = Literal["spoken", "written", "both"]
Role = Literal["provider", "deployer", "unknown"]
MatchMethod = Literal["override", "keywords", "clarify"]

#: The closed set of pre-send checks the UI offers. Recorded with each run so
#: the pilot review can see which step gets skipped; a checklist nothing stores
#: is four clicks that teach nobody anything.
REVIEW_CHECKS: tuple[str, ...] = (
    "de-identified",
    "source-checked",
    "no-conclusion",
    "recipient-confirmed",
)


class ObjectionContext(BaseModel):
    """The context the pilot UI already collects, and nothing more."""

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
    class_override: str | None = Field(
        default=None,
        max_length=8,
        description=(
            "Deterministic category override: an exact stable objection id such as "
            "'3.1'. An unknown id is rejected rather than matched approximately."
        ),
    )
    review_checks: dict[str, bool] = Field(
        default_factory=dict,
        max_length=len(REVIEW_CHECKS),
        description=(
            "The pre-send checklist, recorded with the run. The keys are a closed "
            "set so this cannot become a free-form field for anything an account "
            "executive types."
        ),
    )

    @field_validator("review_checks")
    @classmethod
    def restrict_review_checks(cls, value: dict[str, bool]) -> dict[str, bool]:
        unknown = sorted(set(value) - set(REVIEW_CHECKS))
        if unknown:
            raise ValueError(
                f"unknown review check(s) {unknown}; allowed: {sorted(REVIEW_CHECKS)}"
            )
        return value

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
    """One pinpoint locator against an official act.

    ``reference_id`` is derived from the instrument and the provision, never from the
    objection id, so it cannot be mistaken for a EUR-Lex CELEX number.
    """

    model_config = ConfigDict(extra="forbid")

    reference_id: str
    instrument: str
    locator: str
    url: str
    as_of: str
    verification: Literal["verified", "unverified", "contested"]
    verification_note: str
    counsel_status: Literal["pending", "approved"] = "pending"


class Classification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objection_id: str = Field(
        default="",
        description="Empty when match_method is 'clarify'.",
    )
    category: str
    match_score: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Deterministic ranking signal derived from weighted keyword, persona, "
            "context, and role evidence. NOT a probability."
        ),
    )
    match_method: MatchMethod
    score_basis: str = Field(
        default="",
        description="Human-readable breakdown of the evidence that produced the score.",
    )
    score_is_calibrated: bool = Field(
        default=False,
        description=(
            "Always False: the score is not fitted against labelled data and must not "
            "be presented as a probability."
        ),
    )


class ChannelOutput(BaseModel):
    """Channel-selected primary artefact."""

    model_config = ConfigDict(extra="forbid")

    channel: Channel
    primary_label: Literal["Spoken response", "Written follow-up"]
    primary_text: str


class CopilotResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    spoken: str
    written: str
    channel: Channel
    primary: ChannelOutput
    discovery_question: str
    next_step: str
    crm_note: str


class QualityCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    check_id: str
    passed: bool
    detail: str


class QualityResult(BaseModel):
    """Measured, not asserted. See ``service._evaluate_quality``."""

    model_config = ConfigDict(extra="forbid")

    publishable_for_review: bool
    counsel_status: Literal["pending", "approved"]
    blocking_reasons: list[str] = Field(default_factory=list)
    advisory_reasons: list[str] = Field(default_factory=list)
    checks: list[QualityCheck] = Field(default_factory=list)
    measured: dict[str, float] = Field(default_factory=dict)
    response_source: Literal["approved_card", "clarification"] = "approved_card"


class ClarificationCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objection_id: str
    category: str
    title: str
    match_score: float = Field(ge=0.0, le=1.0)
    score_basis: str


class Clarification(BaseModel):
    """Returned instead of an arbitrary first-match when evidence is weak or tied."""

    model_config = ConfigDict(extra="forbid")

    reason: Literal["no_match", "weak_match", "ambiguous_match"]
    question: str
    hint: str
    candidates: list[ClarificationCandidate] = Field(default_factory=list)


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
    clarification: Clarification | None = None
    feedback_url: str
    review_checks: dict[str, bool] = Field(
        default_factory=dict,
        description="The pre-send checklist as submitted, stored with the run.",
    )


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: int = Field(ge=1, le=5)
    helpful: bool
    used_response: Channel = "both"
    next_step: Literal["scheduled", "not_scheduled", "lost", "unknown"] = "unknown"
    issues: list[Annotated[str, StringConstraints(max_length=200)]] = Field(
        default_factory=list, max_length=10
    )
    comment: str = Field(default="", max_length=2000)


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    request_id: str | None = None
