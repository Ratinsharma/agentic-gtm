"""Rules for the freshness gate. Dates are injected; the live repo is not frozen."""

import importlib.util
from datetime import date
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "check_freshness.py"
_spec = importlib.util.spec_from_file_location("check_freshness", _SCRIPT)
freshness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(freshness)


def test_review_by_fails_only_after_30_days():
    text = """
| claim id | claim | status | source | as-of date | owner | review by | legal review needed | counsel decision ref |
|---|---|---|---|---|---|---|---|---|
| CR-001 | example | unverified | src | 2026-12-01 | owner | 2026-11-20 | No | none |
| CR-002 | example | unverified | src | 2026-12-01 | owner | 2026-11-21 | No | none |
"""
    rows = freshness.claim_register_dates(text)
    assert rows[0][0] == "CR-001"
    today = date(2026, 12, 20)
    overdue = (today - rows[0][2]).days
    not_yet = (today - rows[1][2]).days
    assert overdue == 30
    assert not_yet == 29
    assert not (overdue > freshness.FAIL_AFTER_DAYS)
    assert not (not_yet > freshness.FAIL_AFTER_DAYS)

    later = date(2026, 12, 21)
    assert (later - rows[0][2]).days > freshness.FAIL_AFTER_DAYS
    assert not ((later - rows[1][2]).days > freshness.FAIL_AFTER_DAYS)


def test_as_of_warns_only_after_90_days():
    today = date(2026, 12, 20)
    as_of = date(2026, 9, 22)
    age = (today - as_of).days
    assert age == 89
    assert not (age > freshness.WARN_AFTER_DAYS)
    assert ((today - date(2026, 9, 20)).days > freshness.WARN_AFTER_DAYS)


def test_art50_note_prints_when_deadline_passed_and_cd016_open():
    row = (
        "| `CD-016` | question mentions 2 Dec 2026 | why | depends | affects | open | — | — | — |"
    )
    assert freshness.art50_note(row, date(2026, 12, 2)) is None
    assert freshness.art50_note(row, date(2026, 12, 3)) == freshness.ART50_MESSAGE
    closed = row.replace("| open |", "| decided |")
    assert freshness.art50_note(closed, date(2026, 12, 20)) is None
