"""Tests for the counsel review bundle and the approval gate.

The bundle is working papers for a lawyer. These tests prove it contains the
exact claims submitted for review, the transcribed excerpt record, and every
open counsel question — and that nothing in the repository can present itself
as approved without a recorded decision naming the card.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.objection_copilot.counsel import (
    assert_counsel_status_gate,
    names_identifier,
    parse_counsel_log,
    recorded_decision_ids,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
COUNSEL_LOG = REPO_ROOT / "legal" / "COUNSEL-DECISION-LOG.md"

DECIDED_HEADER = (
    "| ID | Question | Why it is open | Depends on | Affects | Status | Decision "
    "| Decided by | Date |\n"
    "|----|----------|----------------|------------|---------|--------|----------"
    "|--------|------|\n"
)


def _log(tmp_path, decided_rows: str, *, decided_header: str | None = None) -> Path:
    """A counsel log whose `## Decided` table contains `decided_rows`."""
    header = DECIDED_HEADER if decided_header is None else decided_header
    path = tmp_path / "decisions.md"
    path.write_text(
        "# Log\n\n## Open decisions\n\n"
        + DECIDED_HEADER
        + "| `CD-800` | an open question | still open | none | cards.py (1.1) "
        "| open | — | — | — |\n"
        + "\n## Decided\n\n"
        + header
        + decided_rows
        + "\n",
        encoding="utf-8",
    )
    return path


def _approved_card(objection_id: str = "1.1", sources=(), status: str = "approved"):
    return SimpleNamespace(
        objection_id=objection_id, counsel_status=status, sources=list(sources)
    )


def _load_builder():
    path = REPO_ROOT / "benchmarks" / "objection-copilot" / "build_counsel_package.py"
    spec = importlib.util.spec_from_file_location("build_counsel_package", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_gate_parses_the_counsel_log():
    """Every `CD-###` row is parsed, and the Open table is not a decision."""
    rows = parse_counsel_log(COUNSEL_LOG)
    ids = {row["ID"] for row in rows}
    assert {"CD-010", "CD-014", "CD-015", "CD-016", "CD-017"} <= ids
    decided = [row for row in rows if row["section"] == "Decided"]
    assert decided == [], "no lawyer has been engaged; no row may sit in Decided"


def test_counsel_package_contains_exact_claims_and_open_questions(tmp_path):
    builder = _load_builder()
    output = tmp_path / "counsel-review"
    inputs = builder.build_counsel_package(output)
    for name in (
        "README.md",
        "cards.json",
        "excerpts.json",
        "counsel_decisions.json",
        "inputs.json",
    ):
        assert (output / name).is_file(), name
    cards = json.loads((output / "cards.json").read_text(encoding="utf-8"))
    # Structure, not current status: every card is submitted with its claims and
    # its sources whether or not it has been approved.
    assert cards, "the bundle must contain the cards under review"
    for card in cards:
        assert set(card) >= {"objection_id", "claims", "spoken", "counsel_status"}
        assert card["claims"]
        assert card["counsel_status"] in {"pending", "approved"}
    excerpts = json.loads((output / "excerpts.json").read_text(encoding="utf-8"))
    assert "NOT VERIFIED BY COUNSEL" in excerpts["_about"]["status"]
    decisions = json.loads((output / "counsel_decisions.json").read_text(encoding="utf-8"))
    parsed = [row for row in decisions if row["section"] in {"open", "Decided"}]
    assert len(parsed) == len(decisions), "no parsed row may lack a section"
    assert inputs["cards"]["counsel_status"] == sorted(
        {card["counsel_status"] for card in cards}
    )
    from orchestrator.evals.manifest import sha256_file

    assert inputs["counsel_log"]["sha256"] == sha256_file(COUNSEL_LOG)
    assert inputs["excerpts"]["sha256"] == sha256_file(
        REPO_ROOT / "legal" / "ai-act-excerpts.json"
    )


def test_counsel_package_refuses_repo_output_by_default(tmp_path):
    builder = _load_builder()
    inside = REPO_ROOT / "tmp-counsel-package-probe"
    with pytest.raises(PermissionError, match="outside the repository"):
        builder.build_counsel_package(inside)
    assert not inside.exists()


def test_gate_and_bundle_never_disagree_about_the_decided_table(tmp_path):
    """One parser, so the gate cannot pass on rows the bundle never saw."""
    builder = _load_builder()
    log = _log(tmp_path, "| `CD-900` | May card 1.1 be used? | why | none | "
                "cards.py (1.1) | decided | yes | Test Counsel | 2026-09-28 |\n")
    assert recorded_decision_ids(log) == ["CD-900"]
    bundle = {row["ID"] for row in builder.parse_counsel_log(log)
              if row["section"] == "decided"}
    assert bundle == set(recorded_decision_ids(log))


def test_approval_gate_passes_while_nothing_is_approved():
    assert assert_counsel_status_gate() == []


def test_approval_gate_rejects_an_approval_without_a_recorded_decision():
    """An `open` row is a question, not an approval."""
    with pytest.raises(ValueError, match="no Decided row approving"):
        assert_counsel_status_gate([_approved_card()], log_path=COUNSEL_LOG)


def test_approval_gate_accepts_a_recorded_decision_naming_the_card(tmp_path):
    log = _log(
        tmp_path,
        "| `CD-900` | May card 1.1 be used? | why | none | `cards.py` (1.1) "
        "| decided | yes | Test Counsel | 2026-09-28 |\n",
    )
    assert assert_counsel_status_gate([_approved_card()], log_path=log) == [("1.1", "card")]


def test_approval_gate_accepts_a_conditional_approval(tmp_path):
    log = _log(
        tmp_path,
        "| `CD-901` | May card 1.1 be used? | why | none | cards.py (1.1) "
        "| decided — conditions | yes, per counsel | Test Counsel | 2026-09-28 |\n",
    )
    assert assert_counsel_status_gate([_approved_card()], log_path=log) == [("1.1", "card")]


# --- The four false-approval modes the gate previously allowed ---------------


def test_a_rejected_decision_does_not_approve_the_card(tmp_path):
    log = _log(
        tmp_path,
        "| `CD-902` | May card 1.1 be used? | why | none | cards.py (1.1) "
        "| rejected | must not be used | Test Counsel | 2026-09-28 |\n",
    )
    with pytest.raises(ValueError, match="no Decided row approving"):
        assert_counsel_status_gate([_approved_card()], log_path=log)


def test_a_superseded_decision_does_not_approve_the_card(tmp_path):
    log = _log(
        tmp_path,
        "| `CD-903` | May card 1.1 be used? | why | none | cards.py (1.1) "
        "| superseded | withdrawn by CD-904 | Test Counsel | 2026-09-28 |\n",
    )
    with pytest.raises(ValueError, match="no Decided row approving"):
        assert_counsel_status_gate([_approved_card()], log_path=log)


def test_a_decision_about_11_1_does_not_approve_1_1(tmp_path):
    """`1.1` is a substring of `11.1`; a substring is not a scope statement."""
    log = _log(
        tmp_path,
        "| `CD-905` | May card 11.1 be used? | why | none | cards.py (11.1) "
        "| decided | yes | Test Counsel | 2026-09-28 |\n",
    )
    with pytest.raises(ValueError, match="no Decided row approving"):
        assert_counsel_status_gate([_approved_card("1.1")], log_path=log)


def test_a_decision_about_1_1_does_not_approve_1_10_or_10_1(tmp_path):
    log = _log(
        tmp_path,
        "| `CD-906` | May card 1.1 be used? | why | none | cards.py (1.1) "
        "| decided | yes | Test Counsel | 2026-09-28 |\n",
    )
    for other in ("1.10", "10.1", "11.1", "21.1"):
        with pytest.raises(ValueError, match="no Decided row approving"):
            assert_counsel_status_gate([_approved_card(other)], log_path=log)


def test_identifiers_match_as_whole_tokens_only():
    assert names_identifier("cards.py (7.1)", "7.1")
    assert names_identifier("card 7.1 may be used", "7.1")
    assert not names_identifier("cards.py (7.10)", "7.1")
    assert not names_identifier("cards.py (17.1)", "7.1")
    assert not names_identifier("cards.py (7.1.2)", "7.1")


def test_a_subsection_under_decided_is_not_a_decision(tmp_path):
    """`### Withdrawn` is history. It must not read as decided material."""
    log = _log(
        tmp_path,
        "",
        decided_header="",
    )
    log.write_text(
        log.read_text(encoding="utf-8")
        + "\n### Withdrawn\n\n"
        + DECIDED_HEADER
        + "| `CD-907` | May card 3.1 be used? | why | none | cards.py (3.1) "
        "| decided | yes | Test Counsel | 2026-09-28 |\n",
        encoding="utf-8",
    )
    assert recorded_decision_ids(log) == []
    with pytest.raises(ValueError, match="no Decided row approving"):
        assert_counsel_status_gate([_approved_card("3.1")], log_path=log)


def test_an_approved_source_pin_needs_a_decision_naming_the_pin(tmp_path):
    """A decision about the card does not approve the pinpoint under it."""
    log = _log(
        tmp_path,
        "| `CD-908` | May card 1.1 wording be used? | why | none | cards.py (1.1) "
        "| decided | yes, wording only | Test Counsel | 2026-09-28 |\n",
    )
    pin = SimpleNamespace(reference_id="REG-ART-99-7", counsel_status="approved")
    with pytest.raises(ValueError, match="no Decided row approving REG-ART-99-7"):
        assert_counsel_status_gate(
            [_approved_card("1.1", sources=[pin])], log_path=log
        )


def test_an_approved_source_pin_passes_when_the_decision_names_the_pin(tmp_path):
    log = _log(
        tmp_path,
        "| `CD-909` | May pin REG-ART-99-7 be relied on? | why | none "
        "| cards.py (1.1), REG-ART-99-7 | decided | yes | Test Counsel | 2026-09-28 |\n",
    )
    pin = SimpleNamespace(reference_id="REG-ART-99-7", counsel_status="approved")
    assert assert_counsel_status_gate(
        [_approved_card("1.1", sources=[pin], status="pending")], log_path=log
    ) == [("1.1", "REG-ART-99-7")]


def test_one_approved_card_does_not_approve_another(tmp_path):
    log = _log(
        tmp_path,
        "| `CD-910` | May card 4.1 be used? | why | none | cards.py (4.1) "
        "| decided | yes | Test Counsel | 2026-09-28 |\n",
    )
    assert assert_counsel_status_gate([_approved_card("4.1")], log_path=log)
    with pytest.raises(ValueError, match="no Decided row approving"):
        assert_counsel_status_gate([_approved_card("9.1")], log_path=log)
