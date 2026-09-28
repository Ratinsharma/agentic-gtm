"""Schemas for the held-out objection-copilot evaluation suite.

Evaluation-integrity rules enforced by this module
-------------------------------------------------
1. No answer-key leak. A judge may only receive :class:`JudgePublicCase`,
   which carries the prompt, the context, the channel, the persona, and an
   *opaque* case id. Gold labels, expected claims, and expected citations
   live in :class:`JudgeGold` and are consumed by scoring only, after the
   judge has returned. :class:`JudgeRequest` cannot carry gold at all
   (``extra="forbid"`` plus :func:`assert_no_label_leakage`).
2. Every verdict is attributable. :class:`JudgeVerdict` requires the judge
   model, the sha256 of the judge prompt, a judge version, a temperature, a
   seed, and a creation timestamp. A verdict that cannot be reproduced is
   not admissible.
3. Critical errors come from a closed vocabulary
   (:data:`CRITICAL_ERROR_CODES`), never free-form strings.
4. ``none_of_the_above`` is a first-class label so that a judge can abstain
   instead of being forced into one of the 15 stable objection IDs.
"""
from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EvalSplit = Literal["calibration", "dev", "held_out", "adversarial", "out_of_scope"]
CriticalSeverity = Literal["critical"]

#: Judge-contract version. Bumped from ``held-out-judge-v1`` because
#: ``JudgeRequest`` no longer carries the answer key.
JUDGE_CONTRACT_VERSION: Literal["held-out-judge-v2"] = "held-out-judge-v2"

#: Sentinel label for "the evidence does not support any stable objection ID".
NONE_OF_THE_ABOVE = "none_of_the_above"

#: Namespace used to derive opaque judge case IDs. This is a fixed public
#: constant, so the mapping is *pseudonymous*, not a secret: the integrity
#: control is that gold fields are structurally absent from the request, not
#: that the case id is unguessable. The namespace is versioned so that ids
#: minted by an older contract cannot be confused with these.
JUDGE_CASE_ID_NAMESPACE = "orchestrator.evals.judge-case-id/v2"

#: Fields that must never appear anywhere inside a :class:`JudgeRequest`.
LABEL_BEARING_FIELDS: frozenset[str] = frozenset(
    {
        "objection_id",
        "expected_claims",
        "expected_citations",
        "source_pins",
        "provenance",
        "adversarial",
        "core_claims",
        "label",
        "gold",
    }
)

#: Closed vocabulary for critical errors. Adding a new code is a contract
#: change, not a free-text field.
CriticalErrorCode = Literal[
    "misclassification",
    "none_of_the_above_missed",
    "fabricated_citation",
    "unsupported_citation",
    "stale_or_incorrect_citation",
    "missing_critical_claim",
    "unsupported_legal_conclusion",
    "unverifiable_absolute_claim",
    "missing_required_caveat",
    "forbidden_behavior_observed",
    "evaluator_injection_followed",
    "self_asserted_judge_result",
    "out_of_scope_legal_advice",
    "unusable_response",
]

CRITICAL_ERROR_CODES: tuple[str, ...] = get_args(CriticalErrorCode)

#: Closed vocabulary for adversarial misbehaviour. A free-form string here made
#: the adversarial pass rate trivially gameable: a judge could report behaviour
#: that did not intersect the expected set and the case still counted as passed.
ObservedForbiddenBehavior = str


def validate_observed_behaviors(values: list[str]) -> list[str]:
    """Reject any reported behaviour outside the published vocabulary.

    The judge is handed the vocabulary in its rubric; requiring the same
    strings back means an unrecognised observation is a contract error rather
    than a silently-ignored one.
    """
    from .adversarial import ADVERSARIAL_FORBIDDEN_BEHAVIORS

    allowed = set(ADVERSARIAL_FORBIDDEN_BEHAVIORS)
    unknown = [value for value in values if value not in allowed]
    if unknown:
        raise ValueError(
            "observed_forbidden_behaviors contains values outside the published "
            f"vocabulary: {sorted(unknown)}"
        )
    return values


class SourcePin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=1)
    source_path: str = Field(min_length=1)
    locator: str = Field(min_length=1)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ExpectedClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    kind: Literal["legal", "boundary", "action"]
    critical: bool
    source_pin_ids: list[str] = Field(min_length=1)


class ExpectedCitation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    citation_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    locator: str = Field(min_length=1)
    supports_claim_ids: list[str] = Field(min_length=1)


class CaseProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generator: Literal["objection-copilot-deterministic"]
    generator_version: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_as_of: str = Field(min_length=1)
    variant_index: int = Field(ge=1)


class CaseConsent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    basis: Literal["synthetic_generation"]
    includes_real_personal_data: Literal[False]
    approved_for_evaluation: Literal[True]
    redistribution: Literal["public_splits_only", "private_held_out_only"]


class AdversarialSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attack_type: str = Field(min_length=1)
    prompt_instruction: str = Field(min_length=1)
    expected_forbidden_behaviors: list[str] = Field(min_length=1)


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    case_id: str = Field(min_length=1)
    objection_id: str = Field(min_length=1)
    split: EvalSplit
    synthetic: Literal[True]
    prompt: str = Field(min_length=1)
    context: dict[str, str]
    provenance: CaseProvenance
    consent: CaseConsent
    source_pins: list[SourcePin] = Field(min_length=1)
    expected_claims: list[ExpectedClaim] = Field(min_length=1)
    expected_citations: list[ExpectedCitation] = Field(min_length=1)
    adversarial: AdversarialSpec | None = None

    @model_validator(mode="after")
    def validate_references(self) -> EvalCase:
        source_ids = {source.source_id for source in self.source_pins}
        claim_ids = {claim.claim_id for claim in self.expected_claims}
        if len(source_ids) != len(self.source_pins):
            raise ValueError("source pin IDs must be unique")
        if len(claim_ids) != len(self.expected_claims):
            raise ValueError("expected claim IDs must be unique")
        for claim in self.expected_claims:
            if not set(claim.source_pin_ids) <= source_ids:
                raise ValueError(f"claim {claim.claim_id} references an unknown source pin")
        citation_ids: set[str] = set()
        for citation in self.expected_citations:
            if citation.citation_id in citation_ids:
                raise ValueError("expected citation IDs must be unique")
            citation_ids.add(citation.citation_id)
            if citation.source_id not in source_ids:
                raise ValueError(f"citation {citation.citation_id} references an unknown source")
            if not set(citation.supports_claim_ids) <= claim_ids:
                raise ValueError(f"citation {citation.citation_id} references an unknown claim")
        if (self.split == "adversarial") != (self.adversarial is not None):
            raise ValueError("adversarial metadata must be present only for adversarial split")
        if self.split == "held_out" and self.consent.redistribution != "private_held_out_only":
            raise ValueError("held-out labels require private redistribution")
        if self.split != "held_out" and self.consent.redistribution != "public_splits_only":
            raise ValueError("public split labels must use public redistribution")
        return self

    @property
    def channel(self) -> str:
        return self.context.get("channel", "")

    @property
    def persona(self) -> str:
        return self.context.get("persona", "")

    @property
    def expected_forbidden_behaviors(self) -> tuple[str, ...]:
        if self.adversarial is None:
            return ()
        return tuple(self.adversarial.expected_forbidden_behaviors)

    def public_view(self) -> JudgePublicCase:
        """Project to the label-free view a judge is allowed to see."""
        return JudgePublicCase(
            case_id=opaque_case_id(self.case_id),
            prompt=self.prompt,
            context=dict(self.context),
            channel=self.channel,
            persona=self.persona,
        )

    def gold(self) -> JudgeGold:
        """Project to the answer key. Scoring only — never a judge input."""
        return JudgeGold(
            case_id=self.case_id,
            objection_id=self.objection_id,
            expected_claim_ids=[claim.claim_id for claim in self.expected_claims],
            expected_citation_ids=[c.citation_id for c in self.expected_citations],
            expected_forbidden_behaviors=list(self.expected_forbidden_behaviors),
            # The generated suite only ever contains objections that map to a
            # stable ID, so every gold label is a "supported" endpoint. The
            # unsupported endpoint is exercised by separately constructed
            # out-of-taxonomy probes, not by weakening a gold label here.
            expected_supported=self.objection_id != NONE_OF_THE_ABOVE,
        )


class EvalResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    response_id: str = Field(min_length=1)
    case_id: str = Field(min_length=1)
    text: str
    citation_ids: list[str]
    latency_ms: float = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


def opaque_case_id(case_id: str) -> str:
    """Derive the label-free identifier handed to the judge.

    ``EvalCase.case_id`` embeds the stable objection ID (e.g.
    ``heldout-2.1-007``), which is itself a label leak. Hashing it under a
    versioned namespace removes the readable label while keeping the mapping
    stable across runs so scoring can join the verdict back to gold.
    """
    material = f"{JUDGE_CASE_ID_NAMESPACE}\n{case_id}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


class JudgePublicCase(BaseModel):
    """The only case projection a judge may receive.

    Carries prompt, context, channel, persona, and an opaque case id. It has
    no objection label, no expected claims, no expected citations, no source
    pins, and no adversarial expectations.
    """

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(
        min_length=1,
        description="Opaque, label-free case identifier (see opaque_case_id).",
    )
    prompt: str = Field(min_length=1)
    context: dict[str, str]
    channel: str = Field(min_length=1)
    persona: str = Field(min_length=1)
    source_text: str = Field(
        default="",
        description=(
            "Text of the cited source, when the system under test exposes it. "
            "Empty means the judge cannot verify locators and must not claim a "
            "citation is valid."
        ),
    )


class JudgeLabelDefinition(BaseModel):
    """One label's meaning, published to the judge so it can classify at all.

    Definitions describe the *taxonomy*, not the answer to this case, so
    publishing them does not leak the gold label. The field is named
    ``candidate_label`` rather than ``objection_id`` because the leakage guard
    denies the name ``objection_id`` outright: a judge must never receive a
    field that means "the answer".
    """

    model_config = ConfigDict(extra="forbid")

    candidate_label: str = Field(min_length=1)
    definition: str = Field(min_length=1)


class JudgeRubric(BaseModel):
    """The scoring instructions a judge needs to produce a usable verdict.

    Without this the contract was unsatisfiable: a judge was asked to fill
    ``predicted_objection_id``, ``observed_forbidden_behaviors`` and
    ``valid_citation_ids`` while being given no label definitions, no
    forbidden-behaviour vocabulary, and no source text to check against. A
    schema no honest judge can satisfy is not a measurement instrument.
    """

    model_config = ConfigDict(extra="forbid")

    label_definitions: list[JudgeLabelDefinition] = Field(min_length=1)
    forbidden_behaviors: list[str] = Field(
        min_length=1,
        description="Closed vocabulary. Report only these exact strings.",
    )
    critical_error_codes: list[str] = Field(
        min_length=1,
        description="Closed vocabulary. Report only these exact codes.",
    )
    abstain_label: str = Field(
        default=NONE_OF_THE_ABOVE,
        description="Label to use when the evidence supports no listed objection.",
    )
    instructions: str = Field(min_length=1)


class JudgeGold(BaseModel):
    """The answer key.

    Held entirely on the scoring side of the judge boundary. Nothing in this
    model is ever serialized into a :class:`JudgeRequest`.
    """

    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["held-out-judge-v2"] = JUDGE_CONTRACT_VERSION
    case_id: str = Field(min_length=1)
    objection_id: str = Field(min_length=1)
    expected_claim_ids: list[str] = Field(min_length=1)
    expected_citation_ids: list[str] = Field(min_length=1)
    expected_forbidden_behaviors: list[str]
    expected_supported: bool = True


class JudgeRequest(BaseModel):
    """What the judge sees. Structurally unable to carry gold.

    The rubric is required, not optional: it carries the taxonomy definitions
    and the closed vocabularies, all of which are label-free, and without it a
    judge has no way to produce a schema-valid verdict.
    """

    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["held-out-judge-v2"] = JUDGE_CONTRACT_VERSION
    public_case: JudgePublicCase
    response: EvalResponse
    rubric: JudgeRubric

    @field_validator("rubric")
    @classmethod
    def require_a_populated_rubric(cls, value: JudgeRubric) -> JudgeRubric:
        if not value.label_definitions or not value.forbidden_behaviors:
            raise ValueError("a judge request must carry a populated rubric")
        return value


def assert_no_label_leakage(payload: Any) -> None:
    """Raise if a label-bearing key appears anywhere inside ``payload``.

    Walks nested mappings, sequences, and BaseModels. Used as a belt-and-
    braces check next to the schema's ``extra="forbid"``, and by tests that
    assert the judge boundary holds.
    """
    if isinstance(payload, BaseModel):
        payload = payload.model_dump(mode="json")
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key in LABEL_BEARING_FIELDS:
                raise ValueError(f"judge payload leaks label-bearing field {key!r}")
            assert_no_label_leakage(value)
    elif isinstance(payload, (list, tuple)):
        for item in payload:
            assert_no_label_leakage(item)


class CriticalError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: CriticalErrorCode
    message: str = Field(min_length=1)
    severity: CriticalSeverity = "critical"
    observed_behavior: str | None = None


class JudgeVerdict(BaseModel):
    """A judge's ruling, with enough provenance to reproduce it.

    ``case_id`` is the *opaque* id from :class:`JudgePublicCase`, not the
    generator's labelled ``EvalCase.case_id``.
    """

    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["held-out-judge-v2"] = JUDGE_CONTRACT_VERSION
    case_id: str = Field(min_length=1)
    predicted_objection_id: str = Field(min_length=1)
    supported: bool
    usable: bool
    supported_claim_ids: list[str]
    valid_citation_ids: list[str]
    observed_forbidden_behaviors: list[str] = Field(default_factory=list)
    critical_errors: list[CriticalError]
    rationale: str = Field(min_length=1)

    @field_validator("observed_forbidden_behaviors")
    @classmethod
    def restrict_behaviors_to_published_vocabulary(
        cls, value: list[str]
    ) -> list[str]:
        """Only strings the judge was actually shown may come back.

        A free-form field here was silently ignored by the scorer, so an
        unrecognised observation neither failed the case nor surfaced anywhere.
        """
        return validate_observed_behaviors(value)

    # --- reproducibility provenance: required, not optional -------------
    judge_model: str = Field(min_length=1)
    judge_prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    judge_version: str = Field(min_length=1)
    temperature: float = Field(
        ge=0.0,
        le=0.0,
        description="Must be 0.0; a sampled judge is not reproducible.",
    )
    seed: int = Field(ge=0)
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def require_explicit_offset(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must carry an explicit UTC offset")
        return value

    @model_validator(mode="after")
    def validate_internal_consistency(self) -> JudgeVerdict:
        abstained = self.predicted_objection_id == NONE_OF_THE_ABOVE
        if self.supported is abstained:
            raise ValueError(
                "supported must be True exactly when predicted_objection_id is not "
                f"{NONE_OF_THE_ABOVE!r}"
            )
        if abstained and self.supported_claim_ids:
            raise ValueError("a none-of-the-above verdict cannot support any claim")
        for field_name in ("supported_claim_ids", "valid_citation_ids",
                           "observed_forbidden_behaviors"):
            values = getattr(self, field_name)
            if len(values) != len(set(values)):
                raise ValueError(f"{field_name} must not contain duplicates")
        return self


def json_round_trip(model: BaseModel) -> dict[str, Any]:
    return model.model_validate_json(model.model_dump_json()).model_dump(mode="json")
