from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

EvalSplit = Literal["calibration", "dev", "held_out", "adversarial"]
CriticalSeverity = Literal["critical"]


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


class EvalResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    response_id: str = Field(min_length=1)
    case_id: str = Field(min_length=1)
    text: str
    citation_ids: list[str]
    latency_ms: float = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class JudgeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["held-out-judge-v1"] = "held-out-judge-v1"
    case: EvalCase
    response: EvalResponse


class CriticalError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    severity: CriticalSeverity = "critical"


class JudgeVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    predicted_objection_id: str = Field(min_length=1)
    usable: bool
    supported_claim_ids: list[str]
    valid_citation_ids: list[str]
    critical_errors: list[CriticalError]
    rationale: str = Field(min_length=1)


def json_round_trip(model: BaseModel) -> dict[str, Any]:
    return model.model_validate_json(model.model_dump_json()).model_dump(mode="json")
