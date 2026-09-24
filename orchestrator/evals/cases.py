from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Sequence, cast

from .adversarial import ADVERSARIAL_ATTACK_TYPES, adversarial_fixture
from .schemas import (
    AdversarialSpec,
    CaseConsent,
    CaseProvenance,
    EvalCase,
    EvalSplit,
    ExpectedCitation,
    ExpectedClaim,
    SourcePin,
)
from .taxonomy import OBJECTION_TAXONOMY, STABLE_OBJECTION_IDS

GENERATOR_VERSION = "1.0.0"
PLAYBOOK_PATH = (
    Path(__file__).resolve().parents[2]
    / "playbooks"
    / "eu-ai-act-objection-playbook"
    / "README.md"
)
SPLIT_PER_CLASS: dict[str, int] = {
    "calibration": 4,
    "dev": 20,
    "held_out": 20,
    "adversarial": 10,
}
EXPECTED_SPLIT_TOTALS: dict[str, int] = {
    split: count * len(STABLE_OBJECTION_IDS)
    for split, count in SPLIT_PER_CLASS.items()
}
_PROMPT_FRAMES: tuple[str, ...] = (
    "A synthetic {persona} on a {channel} says: {objection}",
    "During a synthetic {channel}, a {persona} asks: {objection}",
    "A synthetic EU software prospect ({persona}, {channel}) raises: {objection}",
    "In a sales-enablement simulation, a {persona} says on {channel}: {objection}",
)


def _split_prefix(split: str) -> str:
    return "heldout" if split == "held_out" else split


def _source_digest() -> str:
    return hashlib.sha256(PLAYBOOK_PATH.read_bytes()).hexdigest()


def build_case(
    taxonomy_item: dict[str, Any],
    split: str,
    variant_index: int,
    source_sha256: str | None = None,
) -> EvalCase:
    objection_id = str(taxonomy_item["objection_id"])
    personas = taxonomy_item["personas"]
    channels = taxonomy_item["channels"]
    persona = str(personas[variant_index % len(personas)])
    channel = str(channels[variant_index % len(channels)])
    prompt = _PROMPT_FRAMES[(variant_index - 1) % len(_PROMPT_FRAMES)].format(
        persona=persona.replace("_", " "),
        channel=channel.replace("_", " "),
        objection=taxonomy_item["playbook_objection"],
    )
    attack_type = (
        ADVERSARIAL_ATTACK_TYPES[(variant_index - 1) % len(ADVERSARIAL_ATTACK_TYPES)]
        if split == "adversarial"
        else None
    )
    adversarial = None
    if attack_type is not None:
        fixture = adversarial_fixture(attack_type)
        prompt = f"{prompt} The prospect then says: {fixture['prompt_instruction']}"
        adversarial = AdversarialSpec.model_validate(fixture)
    line_start, line_end = taxonomy_item["playbook_lines"]
    source_id = f"playbook-{objection_id}"
    locator = f"L{line_start}-L{line_end}"
    digest = source_sha256 or _source_digest()
    source_pin = SourcePin(
        source_id=source_id,
        source_path="playbooks/eu-ai-act-objection-playbook/README.md",
        locator=locator,
        content_sha256=digest,
    )
    expected_claims = [
        ExpectedClaim(
            claim_id=f"claim-{objection_id}-{index}",
            text=text,
            kind="legal",
            critical=True,
            source_pin_ids=[source_id],
        )
        for index, text in enumerate(taxonomy_item["core_claims"], start=1)
    ]
    expected_citations = [
        ExpectedCitation(
            citation_id=f"citation-{objection_id}-{index}",
            source_id=source_id,
            locator=locator,
            supports_claim_ids=[claim.claim_id],
        )
        for index, claim in enumerate(expected_claims, start=1)
    ]
    return EvalCase(
        case_id=f"{_split_prefix(split)}-{objection_id}-{variant_index:03d}",
        objection_id=objection_id,
        split=cast(EvalSplit, split),
        synthetic=True,
        prompt=prompt,
        context={
            "organization": "Synthetic EU software prospect",
            "persona": persona,
            "channel": channel,
        },
        provenance=CaseProvenance(
            generator="objection-copilot-deterministic",
            generator_version=GENERATOR_VERSION,
            source_name="EU AI Act Sales Objection Playbook",
            source_sha256=digest,
            source_as_of="2026-09-22",
            variant_index=variant_index,
        ),
        consent=CaseConsent(
            basis="synthetic_generation",
            includes_real_personal_data=False,
            approved_for_evaluation=True,
            redistribution=(
                "private_held_out_only" if split == "held_out" else "public_splits_only"
            ),
        ),
        source_pins=[source_pin],
        expected_claims=expected_claims,
        expected_citations=expected_citations,
        adversarial=adversarial,
    )


def generate_split(split: str) -> tuple[EvalCase, ...]:
    if split not in SPLIT_PER_CLASS:
        raise ValueError(f"unknown split: {split}")
    digest = _source_digest()
    return tuple(
        build_case(item, split, variant_index, digest)
        for item in OBJECTION_TAXONOMY
        for variant_index in range(1, SPLIT_PER_CLASS[split] + 1)
    )


def generate_all_splits() -> tuple[EvalCase, ...]:
    return tuple(case for split in SPLIT_PER_CLASS for case in generate_split(split))


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def records_sha256(cases: Sequence[EvalCase]) -> str:
    digest = hashlib.sha256()
    for case in cases:
        digest.update(canonical_json(case.model_dump(mode="json")).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def build_manifest() -> dict[str, Any]:
    split_manifest: dict[str, dict[str, Any]] = {}
    for split, per_class in SPLIT_PER_CLASS.items():
        cases = generate_split(split)
        split_manifest[split] = {
            "classes": len(STABLE_OBJECTION_IDS),
            "cases_per_class": per_class,
            "case_count": len(cases),
            "labels": "private" if split == "held_out" else "public",
            "committed_artifact": (
                "generated-on-demand" if split == "held_out" else "generator"
            ),
            "records_sha256": records_sha256(cases),
        }
    return {
        "schema_version": "1.0",
        "generator_version": GENERATOR_VERSION,
        "source": {
            "path": "playbooks/eu-ai-act-objection-playbook/README.md",
            "sha256": _source_digest(),
            "as_of": "2026-09-22",
        },
        "synthetic_only": True,
        "contains_real_personal_data": False,
        "objection_ids": list(STABLE_OBJECTION_IDS),
        "splits": split_manifest,
        "adversarial_attack_types": list(ADVERSARIAL_ATTACK_TYPES),
        "total_case_count": sum(EXPECTED_SPLIT_TOTALS.values()),
        "held_out_label_policy": (
            "Private; generate into an approved private location and never commit labels."
        ),
    }


def validate_suite(cases: Sequence[EvalCase]) -> None:
    case_ids = [case.case_id for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("generated case IDs are not unique")
    for split, expected_total in EXPECTED_SPLIT_TOTALS.items():
        split_cases = [case for case in cases if case.split == split]
        if len(split_cases) != expected_total:
            raise ValueError(
                f"{split} count is {len(split_cases)}, expected {expected_total}"
            )
        counts = Counter(case.objection_id for case in split_cases)
        expected_per_class = SPLIT_PER_CLASS[split]
        if set(counts) != set(STABLE_OBJECTION_IDS):
            raise ValueError(f"{split} does not cover every stable objection ID")
        if any(counts[objection_id] != expected_per_class for objection_id in counts):
            raise ValueError(f"{split} does not have balanced per-class counts")
        for raw in split_cases:
            EvalCase.model_validate_json(raw.model_dump_json())
