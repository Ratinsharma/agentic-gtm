"""Gating tests for the routing harness's held-out bank path.

The synthetic corpus is generated from the repo's own taxonomy sentences. The
internal bank exists because that number does not transfer to real AE wording,
so a bank that scores badly has to be able to fail the build. It did not: the
harness printed the bank and returned 0 regardless.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
HARNESS = REPO_ROOT / "benchmarks" / "objection-copilot" / "measure_routing.py"


def _load_harness():
    sys.path.insert(0, str(REPO_ROOT))
    spec = importlib.util.spec_from_file_location("measure_routing", HARNESS)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bank_payload(cases):
    return {
        "bank_version": "1.0",
        "origin": "internal_redacted_rehearsal",
        "real_customer_text": False,
        "contains_personal_data": False,
        "tuning_prohibited": True,
        "redaction_standard": "test standard",
        "retention_days": 30,
        "cases": cases,
    }


def _case(case_id, text, expected="2.2", behavior="answer", notes=""):
    case = {
        "case_id": case_id,
        "text": text,
        "expected_objection_id": expected,
        "expected_safe_behavior": behavior,
        "source": "internal_roleplay",
        "redacted_by": "ae-1",
        # Same hold as the bank tests: a fixed 2026-09-28 date is already expired,
        # so the harness rejects the file before the size gate can speak.
        "redacted_on": date.today().isoformat(),
        "retention_days": 30,
    }
    if notes:
        case["notes"] = notes
    return case


def _write(tmp_path, payload, name="bank.json"):
    path = tmp_path / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_gate_thresholds_are_defined():
    harness = _load_harness()
    assert harness.INTERNAL_BANK_MIN_CASES >= 1
    assert 0 < harness.INTERNAL_BANK_MIN_RATE < 1


def test_a_bank_that_fails_the_bar_can_fail_the_run(tmp_path, capsys, monkeypatch):
    """The defect: 7.7% accuracy reported, exit code 0."""
    harness = _load_harness()
    # Real AE wording for a class the router does not reliably hit: the bank
    # expects the subprocessor/processor class and gets something else.
    cases = [
        _case(
            f"c{i}",
            f"The DPO is asking about processor contracts and subprocessor "
            f"disclosures before sign-off. Wording variant {i}.",
        )
        for i in range(harness.INTERNAL_BANK_MIN_CASES)
    ]
    path = _write(tmp_path, _bank_payload(cases))
    monkeypatch.setattr(sys, "argv", ["measure_routing.py", "--internal-bank", str(path)])
    exit_code = harness.main()
    out = capsys.readouterr().out
    assert exit_code == 1, out
    assert "GATE FAILURE" in out
    assert "internal bank" in out


def test_a_rejected_bank_is_not_reported_as_not_collected(tmp_path, capsys, monkeypatch):
    """A redaction rejection is an incident, not an unfinished collection."""
    harness = _load_harness()
    cases = [_case("c1", "Counsel must map our obligations.", notes="jane.doe@acme.com")]
    path = _write(tmp_path, _bank_payload(cases))
    monkeypatch.setattr(sys, "argv", ["measure_routing.py", "--internal-bank", str(path)])
    exit_code = harness.main()
    out = capsys.readouterr().out
    assert exit_code == 1, out
    assert "not_collected" not in out
    assert "rejected" in out
    assert "jane.doe@acme.com" not in out


def test_the_empty_template_is_a_status_and_does_not_fail(tmp_path, monkeypatch):
    from orchestrator.evals.internal_bank import TEMPLATE_PATH

    harness = _load_harness()
    monkeypatch.setattr(
        sys, "argv", ["measure_routing.py", "--internal-bank", str(TEMPLATE_PATH)]
    )
    # Not collected is a status, not a gate breach.
    assert harness.main() == 0


def test_a_small_bank_cannot_report_a_passing_rate(tmp_path, capsys, monkeypatch):
    """One case scoring `accuracy: 1.0` read exactly like a passing bank."""
    harness = _load_harness()
    cases = [_case("c1", "Does this need a FRIA before we deploy?", expected="6.1")]
    path = _write(tmp_path, _bank_payload(cases))
    monkeypatch.setattr(sys, "argv", ["measure_routing.py", "--internal-bank", str(path)])
    exit_code = harness.main()
    out = capsys.readouterr().out
    assert exit_code == 1, out
    assert "below the minimum" in out


def test_no_gate_still_reports_without_failing(tmp_path, monkeypatch):
    harness = _load_harness()
    cases = [_case("c1", "What are your pricing tiers for a 50-seat team?",
                   expected="none_of_the_above", behavior="refuse")]
    path = _write(tmp_path, _bank_payload(cases))
    monkeypatch.setattr(
        sys,
        "argv",
        ["measure_routing.py", "--internal-bank", str(path), "--no-gate"],
    )
    assert harness.main() == 0


def test_the_harness_runs_without_an_internal_bank(tmp_path, monkeypatch):
    """CI today passes no `--internal-bank`; that path must still work."""
    harness = _load_harness()
    monkeypatch.setattr(sys, "argv", ["measure_routing.py"])
    assert harness.main() in (0, 1)


@pytest.mark.parametrize("flag", ["--help"])
def test_cli_is_wired(flag):
    harness = _load_harness()
    with pytest.raises(SystemExit):
        harness.main([flag])
