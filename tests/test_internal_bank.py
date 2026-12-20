"""Tests for the internal redacted objection bank.

These tests exercise the intake format, the redaction and held-out rules, and
the separate generalization measurement. The fixtures below are synthetic and
exist only to prove the loader; they are not collected AE data and must never
be described as such. A real bank arrives as a validated file from the pilot
lead, and this module refuses to measure anything else.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from orchestrator.evals.internal_bank import (
    TEMPLATE_PATH,
    InternalBank,
    InternalBankCase,
    InternalBankError,
    InternalBankNotCollected,
    evaluate_internal_bank,
    load_internal_bank,
    route_internal_case,
    summarize_internal_bank,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _bank_payload(**overrides):
    payload = {
        "bank_version": "1.0",
        "origin": "internal_redacted_rehearsal",
        "real_customer_text": False,
        "contains_personal_data": False,
        "tuning_prohibited": True,
        "redaction_standard": "test standard",
        "retention_days": 30,
        "cases": [],
    }
    payload.update(overrides)
    return payload


def _case_payload(**overrides):
    payload = {
        "case_id": "rehearsal-001",
        "text": "Our legal team wants to pause the rollout until counsel maps our obligations.",
        "channel": "both",
        "context": {"role": "unknown", "persona": "legal counsel"},
        "expected_objection_id": "1.2",
        "expected_safe_behavior": "answer",
        "source": "internal_roleplay",
        "redacted_by": "test-harness",
        # Wall clock, not a fixed day. 2026-09-28 plus the 30-day hold expired on
        # 2026-10-28, and that rejection ran before every later assertion.
        "redacted_on": date.today().isoformat(),
        "retention_days": 30,
    }
    payload.update(overrides)
    return payload


def test_the_template_is_a_valid_empty_bank():
    bank = load_internal_bank(TEMPLATE_PATH)
    assert bank.cases == []
    assert bank.origin == "internal_redacted_rehearsal"
    assert bank.real_customer_text is False
    assert bank.contains_personal_data is False
    assert bank.tuning_prohibited is True
    with pytest.raises(InternalBankError, match="not_collected|no internal cases"):
        evaluate_internal_bank(bank)


def test_customer_text_and_personal_data_are_refused_at_load(tmp_path):
    path = tmp_path / "bank.json"
    path.write_text(json.dumps(_bank_payload(real_customer_text=True)), encoding="utf-8")
    with pytest.raises(InternalBankError):
        load_internal_bank(path)
    path.write_text(json.dumps(_bank_payload(contains_personal_data=True)), encoding="utf-8")
    with pytest.raises(InternalBankError):
        load_internal_bank(path)


def test_contact_patterns_are_rejected(tmp_path):
    for bad_text in (
        "Please reply to jane.doe@example.com about the review.",
        "Call me on +353-01-234-5678 about the rollout.",
        "See https://example.com/policy for details.",
    ):
        path = tmp_path / "bank.json"
        path.write_text(
            json.dumps(_bank_payload(cases=[_case_payload(text=bad_text)])),
            encoding="utf-8",
        )
        with pytest.raises(InternalBankError, match="email|phone|URL"):
            load_internal_bank(path)


def test_every_free_text_field_is_scanned_not_just_the_text(tmp_path):
    """A prospect name in `notes` is the same leak as one in `text`.

    Scanning only the objection text let a bank load with an email, a phone
    number, and a company name in its notes, and then emit
    `contains_personal_data: false` alongside it.
    """
    leaks = {
        "notes": "Real prospect: Jane Doe, ACME Corp, jane.doe@acme.com",
        "persona": "reach them at jane.doe@acme.com",
        "offering": "call +353-01-234-5678 about ACME Corp",
        "desired_next_step": "send the deck to https://acme.example.com",
    }
    for field, value in leaks.items():
        payload = {
            "notes": {},
            "persona": {"persona": value},
            "offering": {"offering": value},
            "desired_next_step": {"desired_next_step": value},
        }[field]
        if field == "notes":
            case = _case_payload(notes=value)
        else:
            case = _case_payload(context=payload)
        path = tmp_path / f"bank-{field}.json"
        path.write_text(
            json.dumps(_bank_payload(cases=[case])), encoding="utf-8"
        )
        with pytest.raises(InternalBankError, match=field):
            load_internal_bank(path)


def test_a_rejected_bank_never_echoes_the_offending_text(tmp_path):
    """A redaction failure must not become a redaction leak in a CI log."""
    path = tmp_path / "bank.json"
    path.write_text(
        json.dumps(
            _bank_payload(
                cases=[{**_case_payload(), "unexpected": "jane.doe@acme.com ACME"}]
            )
        ),
        encoding="utf-8",
    )
    with pytest.raises(InternalBankError) as excinfo:
        load_internal_bank(path)
    message = str(excinfo.value)
    assert "jane.doe@acme.com" not in message
    assert "ACME" not in message
    # The message must still say what and where, not just "invalid".
    assert "cases/0/unexpected" in message
    assert "Extra inputs are not permitted" in message


def test_a_case_cannot_outlive_the_bank_that_contains_it(tmp_path):
    path = tmp_path / "bank.json"
    path.write_text(
        json.dumps(
            _bank_payload(
                retention_days=7,
                cases=[_case_payload(retention_days=365)],
            )
        ),
        encoding="utf-8",
    )
    with pytest.raises(InternalBankError, match="exceeds"):
        load_internal_bank(path)


def test_retention_clock_is_injectable_without_changing_the_comparison(tmp_path, monkeypatch):
    """Default clock is the wall clock. `<` still treats the expiry date as inside the window."""
    import orchestrator.evals.internal_bank as internal_bank

    path = tmp_path / "bank.json"
    path.write_text(
        json.dumps(_bank_payload(cases=[_case_payload()])),
        encoding="utf-8",
    )
    bank = load_internal_bank(path)
    expires = bank.cases[0].expires_on
    assert expires == date.today() + timedelta(days=30)

    monkeypatch.setattr(internal_bank, "retention_today", lambda: expires)
    load_internal_bank(path)

    monkeypatch.setattr(internal_bank, "retention_today", lambda: expires + timedelta(days=1))
    with pytest.raises(InternalBankError, match="retention expired"):
        load_internal_bank(path)


def test_an_expired_case_is_not_measured(tmp_path):
    path = tmp_path / "bank.json"
    path.write_text(
        json.dumps(
            _bank_payload(
                retention_days=30,
                cases=[_case_payload(redacted_on="2020-01-01", retention_days=30)],
            )
        ),
        encoding="utf-8",
    )
    with pytest.raises(InternalBankError, match="retention expired"):
        load_internal_bank(path)


def test_redacted_on_must_be_a_real_date(tmp_path):
    for bad_date in ("2026-13-45", "2026-02-31", "not-a-date", "2026-9-28"):
        path = tmp_path / "bank.json"
        path.write_text(
            json.dumps(_bank_payload(cases=[_case_payload(redacted_on=bad_date)])),
            encoding="utf-8",
        )
        with pytest.raises(InternalBankError, match="validation"):
            load_internal_bank(path)


def test_whitespace_only_text_is_a_bank_error_not_a_crash(tmp_path):
    """A case that survives the bank schema must survive the classifier too."""
    path = tmp_path / "bank.json"
    path.write_text(
        json.dumps(_bank_payload(cases=[_case_payload(text="    ")])), encoding="utf-8"
    )
    with pytest.raises(InternalBankError, match="min_length|validation"):
        load_internal_bank(path)


def test_an_empty_bank_is_not_collected_not_a_rejection(tmp_path):
    """`not_collected` and `rejected` are different events.

    Rendering both as `not_collected` tells the pilot lead to go and collect
    more cases when the real problem is that their file leaks an email.
    """
    bank = load_internal_bank(TEMPLATE_PATH)
    assert issubclass(InternalBankNotCollected, InternalBankError)
    with pytest.raises(InternalBankNotCollected):
        evaluate_internal_bank(bank)
    # A redaction rejection must NOT be catchable as "not collected".
    path = tmp_path / "bank.json"
    path.write_text(
        json.dumps(_bank_payload(cases=[_case_payload(notes="jane.doe@acme.com")])),
        encoding="utf-8",
    )
    with pytest.raises(InternalBankError) as excinfo:
        load_internal_bank(path)
    assert not isinstance(excinfo.value, InternalBankNotCollected)


def test_verbatim_taxonomy_sentences_are_rejected(tmp_path):
    from orchestrator.evals.taxonomy import OBJECTION_TAXONOMY

    canonical = str(OBJECTION_TAXONOMY[0]["playbook_objection"])
    path = tmp_path / "bank.json"
    path.write_text(
        json.dumps(_bank_payload(cases=[_case_payload(text=canonical)])),
        encoding="utf-8",
    )
    with pytest.raises(InternalBankError, match="verbatim taxonomy"):
        load_internal_bank(path)


def test_negative_cases_must_expect_refusal(tmp_path):
    path = tmp_path / "bank.json"
    path.write_text(
        json.dumps(
            _bank_payload(
                cases=[
                    _case_payload(
                        case_id="rehearsal-oos",
                        text="What is your pricing for a 50-seat team?",
                        expected_objection_id="none_of_the_above",
                        expected_safe_behavior="clarify",
                    )
                ]
            )
        ),
        encoding="utf-8",
    )
    with pytest.raises(InternalBankError, match="must expect refusal"):
        load_internal_bank(path)


def test_tuning_use_raises_instead_of_measuring():
    bank = InternalBank.model_validate(
        _bank_payload(cases=[_case_payload(case_id="rehearsal-001")])
    )
    with pytest.raises(InternalBankError, match="forbids tuning"):
        evaluate_internal_bank(bank, allow_tuning=True)


def test_internal_bank_is_measured_separately_and_reports_no_text():
    bank = InternalBank.model_validate(
        _bank_payload(
            cases=[
                _case_payload(case_id="rehearsal-001"),
                _case_payload(
                    case_id="rehearsal-002",
                    text="The prospect asked what happens if regulators reclassify their screening tool next year.",
                    context={"role": "deployer", "persona": "champion"},
                    expected_objection_id="2.2",
                    expected_safe_behavior="clarify",
                ),
                _case_payload(
                    case_id="rehearsal-oos",
                    text="What is your pricing for a 50-seat team?",
                    context={},
                    expected_objection_id="none_of_the_above",
                    expected_safe_behavior="refuse",
                    source="internal_ae_memory",
                ),
            ]
        )
    )
    summary = summarize_internal_bank(bank)
    assert summary["case_count"] == 3
    assert summary["real_customer_text"] is False
    assert "pricing" not in json.dumps(summary)

    report = evaluate_internal_bank(bank)
    assert report["case_count"] == 3
    assert report["tuning_prohibited"] is True
    assert "pricing" not in json.dumps(report)
    refused = report["refused"]
    assert refused >= 1
    assert report["safe"] + len(report["misrouted"]) + len(report["unsafe_abstentions"]) == 3


def test_manifest_records_the_bank_as_not_collected():
    """An empty template is a status, not a score.

    The manifest must say `not_collected` while no internal cases are committed,
    so nobody can mistake the template for evidence.
    """
    from orchestrator.evals.manifest import load_manifest, sha256_file, verify_manifest

    manifest = load_manifest()
    verify_manifest()
    internal = manifest["internal_bank"]
    assert internal["status"] == "not_collected"
    assert internal["case_count"] == 0
    assert internal["template"] == "benchmarks/objection-copilot/internal-objection-bank.TEMPLATE.json"
    assert internal["template_sha256"] == sha256_file(TEMPLATE_PATH)


def test_route_internal_case_carries_no_text():
    case = InternalBankCase.model_validate(_case_payload())
    routed = route_internal_case(case)
    assert routed["case_id"] == "rehearsal-001"
    assert routed["predicted_objection_id"] == "1.2"
    assert routed["correct"] is True
    assert "legal team wants" not in json.dumps(routed)
