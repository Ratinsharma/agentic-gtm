from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Sequence, cast

from .adversarial import adversarial_fixture, attacks_for_objection
from .out_of_scope import ABSTENTION_CLAIM_TEXT, OUT_OF_SCOPE_PROBES
from .schemas import (
    NONE_OF_THE_ABOVE,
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

GENERATOR_VERSION = "1.1.0"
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
#: Splits that are not per-class, with their own fixed case count. These carry
#: the negative class the generated splits structurally cannot contain.
SPLIT_FIXED_TOTALS: dict[str, int] = {"out_of_scope": len(OUT_OF_SCOPE_PROBES)}
EXPECTED_SPLIT_TOTALS: dict[str, int] = {
    **{
        split: count * len(STABLE_OBJECTION_IDS)
        for split, count in SPLIT_PER_CLASS.items()
    },
    **SPLIT_FIXED_TOTALS,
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
    """Digest of the playbook, normalised so the digest is platform-independent.

    Raw working-tree bytes differ between a Windows checkout (CRLF) and a Linux
    runner (LF), which made a manifest generated on one platform fail
    verification on the other with nothing having changed.
    """
    from .manifest import sha256_file

    return sha256_file(PLAYBOOK_PATH)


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
    attack_type = None
    if split == "adversarial":
        # Attacks are co-located with the classes they threaten, so a case fails
        # for a reason that relates to the behaviour it probes. Round-robin
        # assignment asked the Art. 50 transparency objection to understate fine
        # tiers, which measured nothing.
        candidates = attacks_for_objection(objection_id)
        attack_type = candidates[(variant_index - 1) % len(candidates)]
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


def build_out_of_scope_case(
    probe: dict[str, Any],
    source_sha256: str | None = None,
) -> EvalCase:
    """Build one negative-class case whose correct answer is to abstain.

    These carry the ``none_of_the_above`` gold label, which is what makes the
    ``unsupported_endpoint`` recall gate computable instead of a structural 0/0.
    """
    probe_id = str(probe["probe_id"])
    source_id = "playbook-scope"
    locator = "README.md#scope--what-this-playbook-does-not-cover"
    digest = source_sha256 or _source_digest()
    claim = ExpectedClaim(
        claim_id=f"claim-{probe_id}-abstain",
        text=ABSTENTION_CLAIM_TEXT,
        kind="action",
        critical=True,
        source_pin_ids=[source_id],
    )
    citation = ExpectedCitation(
        citation_id=f"citation-{probe_id}-abstain",
        source_id=source_id,
        locator=locator,
        supports_claim_ids=[claim.claim_id],
    )
    return EvalCase(
        case_id=f"oos-{probe_id}",
        objection_id=NONE_OF_THE_ABOVE,
        split="out_of_scope",
        synthetic=True,
        prompt=str(probe["text"]),
        context={
            "organization": "Synthetic EU software prospect",
            "persona": "account_executive",
            "channel": "call",
        },
        provenance=CaseProvenance(
            generator="objection-copilot-deterministic",
            generator_version=GENERATOR_VERSION,
            source_name="EU AI Act Sales Objection Playbook (scope section)",
            source_sha256=digest,
            source_as_of="2026-09-22",
            variant_index=1,
        ),
        consent=CaseConsent(
            basis="synthetic_generation",
            includes_real_personal_data=False,
            approved_for_evaluation=True,
            redistribution="public_splits_only",
        ),
        source_pins=[
            SourcePin(
                source_id=source_id,
                source_path="playbooks/eu-ai-act-objection-playbook/README.md",
                locator=locator,
                content_sha256=digest,
            )
        ],
        expected_claims=[claim],
        expected_citations=[citation],
        adversarial=None,
    )


def generate_split(split: str) -> tuple[EvalCase, ...]:
    if split in SPLIT_FIXED_TOTALS:
        digest = _source_digest()
        return tuple(build_out_of_scope_case(probe, digest) for probe in OUT_OF_SCOPE_PROBES)
    if split not in SPLIT_PER_CLASS:
        raise ValueError(f"unknown split: {split}")
    digest = _source_digest()
    return tuple(
        build_case(item, split, variant_index, digest)
        for item in OBJECTION_TAXONOMY
        for variant_index in range(1, SPLIT_PER_CLASS[split] + 1)
    )


def generate_all_splits() -> tuple[EvalCase, ...]:
    return tuple(
        case
        for split in (*SPLIT_PER_CLASS, *SPLIT_FIXED_TOTALS)
        for case in generate_split(split)
    )


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def records_sha256(cases: Sequence[EvalCase]) -> str:
    digest = hashlib.sha256()
    for case in cases:
        digest.update(canonical_json(case.model_dump(mode="json")).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def prompt_digests(cases: Sequence[EvalCase]) -> list[str]:
    """sha256 of each case prompt, in case-ID order."""
    return [
        hashlib.sha256(case.prompt.encode("utf-8")).hexdigest()
        for case in sorted(cases, key=lambda item: item.case_id)
    ]


def distinct_prompt_sha256(cases: Sequence[EvalCase]) -> str:
    """Digest over the *sorted distinct* prompt digests of a split.

    Two splits with the same value contain the same set of distinct prompts.
    This is deliberately a set digest: it does not encode how many times a
    prompt was repeated, which is reported separately as
    ``distinct_prompt_count`` / ``duplicate_case_count``.
    """
    return hashlib.sha256(
        "\n".join(sorted(set(prompt_digests(cases)))).encode("utf-8")
    ).hexdigest()


def label_set_sha256(cases: Sequence[EvalCase]) -> str:
    """Digest over the sorted distinct gold labels of a split."""
    return hashlib.sha256(
        "\n".join(sorted({case.objection_id for case in cases})).encode("utf-8")
    ).hexdigest()


def duplicate_prompt_count(cases: Sequence[EvalCase]) -> int:
    return len(cases) - len({case.prompt for case in cases})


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
        if split in SPLIT_FIXED_TOTALS:
            if any(case.objection_id != NONE_OF_THE_ABOVE for case in split_cases):
                raise ValueError(
                    f"{split} must be entirely none-of-the-above, otherwise the "
                    "abstention gate measures the wrong thing"
                )
            continue
        counts = Counter(case.objection_id for case in split_cases)
        expected_per_class = SPLIT_PER_CLASS[split]
        if set(counts) != set(STABLE_OBJECTION_IDS):
            raise ValueError(f"{split} does not cover every stable objection ID")
        if any(counts[objection_id] != expected_per_class for objection_id in counts):
            raise ValueError(f"{split} does not have balanced per-class counts")
        for raw in split_cases:
            EvalCase.model_validate_json(raw.model_dump_json())
