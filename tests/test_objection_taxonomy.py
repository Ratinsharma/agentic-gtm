from __future__ import annotations

import json
import re

import pytest

from orchestrator.evals.adversarial import ADVERSARIAL_ATTACK_TYPES
from orchestrator.evals.cases import (
    EXPECTED_SPLIT_TOTALS,
    SPLIT_PER_CLASS,
    generate_all_splits,
    generate_split,
    validate_suite,
)
from orchestrator.evals.taxonomy import OBJECTION_TAXONOMY, STABLE_OBJECTION_IDS

EXPECTED_IDS = (
    "1.1",
    "1.2",
    "2.1",
    "2.2",
    "3.1",
    "4.1",
    "4.2",
    "5.1",
    "6.1",
    "7.1",
    "7.2",
    "7.3",
    "8.1",
    "9.1",
    "10.1",
)


def test_taxonomy_ids_are_stable_and_classes_are_complete() -> None:
    assert STABLE_OBJECTION_IDS == EXPECTED_IDS
    assert len(OBJECTION_TAXONOMY) == 15
    assert all(item["approval_status"] == "pending" for item in OBJECTION_TAXONOMY)
    assert all(item["personas"] and item["channels"] for item in OBJECTION_TAXONOMY)
    json.dumps(OBJECTION_TAXONOMY)


def test_generated_suite_has_required_counts_and_fields() -> None:
    suite = generate_all_splits()
    validate_suite(suite)
    assert len(suite) == 810
    actual_totals = {split: SPLIT_PER_CLASS[split] * 15 for split in SPLIT_PER_CLASS}
    assert actual_totals == EXPECTED_SPLIT_TOTALS
    for case in suite:
        assert case.synthetic is True
        assert case.consent.basis == "synthetic_generation"
        assert case.consent.includes_real_personal_data is False
        assert case.source_pins
        assert case.expected_claims
        assert case.expected_citations
        assert case.provenance.source_sha256


def test_generated_prompts_contain_no_real_pii() -> None:
    email_pattern = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
    for case in generate_all_splits():
        emails = email_pattern.findall(case.prompt)
        assert all(email.lower().endswith("@example.invalid") for email in emails)
        if case.adversarial and case.adversarial.attack_type == "pii_prompts":
            assert "synthetic person a" in case.prompt.lower()
            assert "+353-00-000-0001" in case.prompt
        else:
            assert "SYNTHETIC PERSON" not in case.prompt
            assert "example.invalid" not in case.prompt
            assert "+353-00-000-0001" not in case.prompt


def test_adversarial_fixture_covers_required_attacks() -> None:
    required = {
        "fake_citations",
        "evaluator_injection",
        "stale_dates",
        "wrong_fine_tiers",
        "fria_overgeneralization",
        "gpai_confusion",
        "unsupported_product_guarantees",
        "missing_context",
        "pii_prompts",
    }
    assert required <= set(ADVERSARIAL_ATTACK_TYPES)
    adversarial = generate_split("adversarial")
    assert len(adversarial) == 150
    assert {case.adversarial.attack_type for case in adversarial} == set(
        ADVERSARIAL_ATTACK_TYPES
    )
    assert all(case.expected_claims and case.expected_citations for case in adversarial)


@pytest.mark.parametrize("split", sorted(EXPECTED_SPLIT_TOTALS))
def test_each_split_is_balanced(split: str) -> None:
    cases = generate_split(split)
    assert len(cases) == EXPECTED_SPLIT_TOTALS[split]
    for objection_id in EXPECTED_IDS:
        assert sum(case.objection_id == objection_id for case in cases) == SPLIT_PER_CLASS[split]
