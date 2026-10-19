"""Approval gating for counsel status.

This module cannot approve anything. It can only refuse a state in which
``counsel_status`` says `approved` without a recorded counsel decision that
approves the named material. That is the entire point: approval lives in
``legal/COUNSEL-DECISION-LOG.md``, and code, cards, tests, drills, and releases
are downstream of it.

The mapping rule is deliberately narrow, and it is evaluated row by row:

* Only rows in the ``## Decided`` section count. Rows under ``## Open decisions``
  are questions, not decisions, and no subsection (``### Withdrawn``,
  ``### Superseded``) is a decision section.
* Only rows whose ``Status`` column is ``decided`` or ``decided - conditions``
  count. An ``open`` row approves nothing.
* Only rows that do not record a refusal count. A decision cell reading
  "rejected", "declined", "must not be used", or "not approved" refuses the
  material it names.
* Material is named by whole identifier, never by substring. A decision about
  card ``11.1`` does not approve ``1.1``, and one about card ``7.1`` does not
  approve ``7.10``. A decision about Art 99 paragraphs does not silently approve
  card 7.1.
* A source pin is approved only when the decision names the pin itself, not
  merely the card it hangs from.

A passing drill never counts at all.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COUNSEL_LOG = REPO_ROOT / "legal" / "COUNSEL-DECISION-LOG.md"

#: Table sections that carry decisions. Anything else — including subsections
#: under ``## Decided`` — is prose or history, never an approval.
_DECIDED_SECTION = "decided"
_OPEN_SECTION = "open"

#: The headings those section values come from.
_OPEN_HEADING = "Open decisions"
_DECIDED_HEADING = "Decided"

#: Status vocabulary prefixes that record a decision (see the log's own table).
_DECIDED_STATUS_PREFIXES = ("decided",)

#: Substrings that mark a decision cell as a refusal. A refusal never approves,
#: however affirmatively the row is otherwise worded.
_REFUSAL_MARKERS = (
    "reject",
    "declin",
    "must not",
    "not approved",
    "no —",
    "no -",
    "refus",
    "withdrawn",
)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class CounselLogError(ValueError):
    """Raised when the counsel decision log cannot be read as a decision record."""


def _clean_cell(value: str) -> str:
    text = value.strip()
    if text.startswith("`") and text.endswith("`") and len(text) >= 2:
        text = text[1:-1]
    return _CONTROL_RE.sub("", text).strip()


def parse_counsel_log(path: str | Path = DEFAULT_COUNSEL_LOG) -> list[dict[str, str]]:
    """Parse the counsel decision tables into structured rows.

    Only the tables under `## Open decisions` and `## Decided` are read. Any
    other heading — including a ``###`` subsection — closes the current table,
    so a withdrawn or superseded block cannot be mistaken for decided material.
    """
    text = Path(path).read_text(encoding="utf-8")
    rows: list[dict[str, str]] = []
    section = ""
    headers: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        heading = _HEADING_RE.match(stripped)
        if heading:
            title = heading.group(2).strip()
            if title == _OPEN_HEADING:
                section = _OPEN_SECTION
            elif title == _DECIDED_HEADING:
                section = _DECIDED_SECTION
            else:
                section = ""
            headers = []
            continue
        if not stripped.startswith("|"):
            continue
        cells = [_clean_cell(part) for part in stripped.strip("|").split("|")]
        if not headers:
            if cells and cells[0] == "ID":
                headers = cells
            continue
        if len(cells) < len(headers):
            continue
        row = dict(zip(headers, cells[: len(headers)], strict=False))
        row["section"] = section
        row_id = row.get("ID", "")
        if not row_id or set(row_id) <= {"-", ":"}:
            continue
        rows.append(row)
    return rows


def decided_rows(log_path: str | Path = DEFAULT_COUNSEL_LOG) -> list[dict[str, str]]:
    """Rows of the `## Decided` table, in file order."""
    return [row for row in parse_counsel_log(log_path) if row.get("section") == _DECIDED_SECTION]


def recorded_decision_ids(log_path: str | Path = DEFAULT_COUNSEL_LOG) -> list[str]:
    """Stable `CD-###` rows present in the Decided section, in file order."""
    ids: list[str] = []
    for row in decided_rows(log_path):
        row_id = row.get("ID", "")
        if row_id.startswith("CD-") and row_id not in ids:
            ids.append(row_id)
    return ids


def _status_is_decided(status: str) -> bool:
    normalized = _clean_cell(status).casefold()
    return any(normalized.startswith(prefix) for prefix in _DECIDED_STATUS_PREFIXES)


def _decision_is_refusal(*cells: str) -> bool:
    haystack = " ".join(_clean_cell(cell).casefold() for cell in cells)
    return any(marker in haystack for marker in _REFUSAL_MARKERS)


def names_identifier(text: str, identifier: str) -> bool:
    """Whether `text` names `identifier` as a standalone token.

    Token-aware rather than substring-aware: `1.1` matches "card 1.1" and
    "cards.py (1.1)" but not "11.1", "10.1", or "1.10".
    """
    token = identifier.strip()
    if not token:
        return False
    pattern = rf"(?<![\w.]){re.escape(token)}(?!\.?\d)"
    return re.search(pattern, text) is not None


def _row_scope_text(row: dict[str, str]) -> str:
    return " ".join(
        row.get(column, "")
        for column in ("Affects", "Question", "Why it is open", "Depends on", "Decision")
    )


def approving_rows(log_path: str | Path, identifier: str) -> list[str]:
    """IDs of Decided rows that actually approve `identifier`."""
    approving: list[str] = []
    for row in decided_rows(log_path):
        if not _status_is_decided(row.get("Status", "")):
            continue
        if _decision_is_refusal(row.get("Decision", ""), row.get("Status", "")):
            continue
        if names_identifier(_row_scope_text(row), identifier):
            approving.append(row.get("ID", ""))
    return approving


def approved_material(
    cards: Sequence[Any],
) -> list[tuple[str, str]]:
    """Every card or source pin currently marked approved.

    Returns `(objection_id, location)` pairs where location is `card` or a
    source `reference_id`. An empty list is the expected state of this
    repository: no lawyer has been engaged.
    """
    approved: list[tuple[str, str]] = []
    for card in cards:
        if getattr(card, "counsel_status", "pending") == "approved":
            approved.append((str(card.objection_id), "card"))
        for source in getattr(card, "sources", ()) or ():
            if getattr(source, "counsel_status", "pending") == "approved":
                approved.append((str(card.objection_id), str(source.reference_id)))
    return approved


def assert_counsel_status_gate(
    cards: Sequence[Any] | None = None,
    log_path: str | Path = DEFAULT_COUNSEL_LOG,
) -> list[tuple[str, str]]:
    """Fail unless every approval is backed by a recorded decision naming it.

    Returns the approved material for callers that need to report it. The
    common case returns `[]`: nothing is approved, so there is nothing to check.
    """
    from .cards import APPROVED_CARDS

    checked = APPROVED_CARDS if cards is None else cards
    approved = approved_material(checked)
    if not approved:
        return []

    violations: list[str] = []
    for objection_id, location in approved:
        # A source pin is its own unit of approval: the decision must name the
        # pin, not merely the card the pin hangs from.
        target = objection_id if location == "card" else location
        if not approving_rows(log_path, target):
            violations.append(
                f"{objection_id} is approved at {location} with no Decided row "
                f"approving {target}"
            )
    if violations:
        raise ValueError("; ".join(violations))
    return approved
