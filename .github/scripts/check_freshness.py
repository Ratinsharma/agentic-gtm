#!/usr/bin/env python3
"""Warn when knowledge dates are stale. Fail when a next review is overdue.

Reads ``AS_OF`` / ``KNOWLEDGE_VERSION`` and the claim-register review dates.
A date older than 90 days is a warning. A claim-register "review by" date more
than 30 days in the past is a failure. Known stale items are printed and do
not, by themselves, change the exit code.

Exit 0 when there is no overdue review. Exit 1 when there is.
"""

from __future__ import annotations

import re
import sys
from datetime import date, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WARN_AFTER_DAYS = 90
FAIL_AFTER_DAYS = 30
ART50_DEADLINE = date(2026, 12, 2)
ART50_MESSAGE = "Art 50(2) transitional deadline 2 Dec 2026 passed — CD-016 open"

_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _parse_date(value: str) -> date | None:
    match = _DATE_RE.search(value)
    if match is None:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y-%m-%d").date()
    except ValueError:
        return None


def _age_days(today: date, then: date) -> int:
    return (today - then).days


def knowledge_dates() -> list[tuple[str, date]]:
    """AS_OF constants and the date embedded in KNOWLEDGE_VERSION."""
    root = str(REPO_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)
    from orchestrator.compliance_checker import AS_OF as checker_as_of
    from orchestrator.evals.manifest import PLAYBOOK_AS_OF
    from orchestrator.objection_copilot.cards import AS_OF, KNOWLEDGE_VERSION

    found: list[tuple[str, date]] = []
    for label, raw in (
        ("orchestrator.objection_copilot.cards.AS_OF", AS_OF),
        ("orchestrator.compliance_checker.AS_OF", checker_as_of),
        ("orchestrator.evals.manifest.PLAYBOOK_AS_OF", PLAYBOOK_AS_OF),
    ):
        parsed = _parse_date(str(raw))
        if parsed is not None:
            found.append((label, parsed))
    version_date = _parse_date(str(KNOWLEDGE_VERSION))
    if version_date is not None:
        found.append(("KNOWLEDGE_VERSION", version_date))
    return found


def _table_cells(line: str) -> list[str]:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return []
    return [cell.strip() for cell in stripped.strip("|").split("|")]


def claim_register_dates(text: str) -> list[tuple[str, date | None, date | None]]:
    """Return (claim id, as-of, review-by) for each register row."""
    rows: list[tuple[str, date | None, date | None]] = []
    header: list[str] | None = None
    as_of_idx = review_idx = id_idx = None
    for line in text.splitlines():
        cells = _table_cells(line)
        if not cells:
            continue
        lowered = [cell.lower() for cell in cells]
        if header is None:
            if "claim id" in lowered and "review by" in lowered:
                header = lowered
                id_idx = lowered.index("claim id")
                as_of_idx = lowered.index("as-of date") if "as-of date" in lowered else None
                review_idx = lowered.index("review by")
            continue
        if all(set(cell) <= {"-", ":"} or cell == "" for cell in cells):
            continue
        if id_idx is None or review_idx is None or id_idx >= len(cells):
            continue
        claim_id = cells[id_idx]
        if not claim_id.startswith("CR-"):
            continue
        as_of = (
            _parse_date(cells[as_of_idx])
            if as_of_idx is not None and as_of_idx < len(cells)
            else None
        )
        review = _parse_date(cells[review_idx]) if review_idx < len(cells) else None
        rows.append((claim_id, as_of, review))
    return rows


def art50_note(counsel_text: str, today: date) -> str | None:
    """Print when the Art 50(2) transitional deadline has passed and CD-016 is open."""
    if today <= ART50_DEADLINE:
        return None
    for line in counsel_text.splitlines():
        cells = _table_cells(line)
        if not cells or "CD-016" not in cells[0]:
            continue
        status = cells[5].strip("`") if len(cells) > 5 else ""
        if status == "open":
            return ART50_MESSAGE
    return None


def evaluate(today: date, repo: Path) -> tuple[list[str], list[str], list[str]]:
    warnings: list[str] = []
    failures: list[str] = []
    notes: list[str] = []

    for label, then in knowledge_dates():
        age = _age_days(today, then)
        if age > WARN_AFTER_DAYS:
            warnings.append(f"{label} {then.isoformat()} is {age} days old")

    register_path = repo / "playbooks" / "CLAIM-REGISTER.md"
    register = register_path.read_text(encoding="utf-8")
    for claim_id, as_of, review_by in claim_register_dates(register):
        if as_of is not None and _age_days(today, as_of) > WARN_AFTER_DAYS:
            warnings.append(
                f"{claim_id} as-of {as_of.isoformat()} is {_age_days(today, as_of)} days old"
            )
        if review_by is None:
            failures.append(f"{claim_id} has no parseable review-by date")
            continue
        overdue = _age_days(today, review_by)
        if overdue > FAIL_AFTER_DAYS:
            failures.append(
                f"{claim_id} review by {review_by.isoformat()} is {overdue} days past"
            )

    counsel = (repo / "legal" / "COUNSEL-DECISION-LOG.md").read_text(encoding="utf-8")
    note = art50_note(counsel, today)
    if note is not None:
        notes.append(note)
    return warnings, failures, notes


def main() -> int:
    today = date.today()
    warnings, failures, notes = evaluate(today, REPO_ROOT)
    for note in notes:
        print(note)
    for warning in warnings:
        print(f"WARN {warning}")
    for failure in failures:
        print(f"FAIL {failure}")
    if not warnings and not failures and not notes:
        print(f"freshness ok as of {today.isoformat()}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
