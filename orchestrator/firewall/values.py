"""Numeric, date, and unit comparisons shared by the pack loader and verifier."""

from __future__ import annotations

import re
from datetime import date

from orchestrator.firewall.types import ClaimValue, RiskToken

NUMERIC_KINDS = frozenset({"number", "percent", "currency", "duration", "date", "year"})

_MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

_SINGULAR = {"day", "hour", "minute", "week", "month", "year", "user", "seat"}


def canon_amount(amount: float) -> str:
    if abs(amount - round(amount)) < 1e-9:
        return str(int(round(amount)))
    return f"{amount:.4f}".rstrip("0").rstrip(".")


def norm_unit(unit: str | None) -> str | None:
    if unit is None:
        return None
    parts: list[str] = []
    for part in re.sub(r"\s+", " ", unit.lower()).strip().split(" "):
        if part.endswith("s") and part[:-1] in _SINGULAR:
            part = part[:-1]
        parts.append(part)
    return " ".join(parts)


_MINUTE_FACTORS = {"minute": 1, "hour": 60, "day": 1440, "week": 10080}


def duration_minutes(amount: float | None, unit: str | None) -> float | None:
    """Exact minutes for minute, hour, day, and week. Month, year, and business stay None."""

    if amount is None or unit is None:
        return None
    norm = norm_unit(unit)
    if norm is None:
        return None
    parts = norm.split()
    if len(parts) != 1:
        return None
    factor = _MINUTE_FACTORS.get(parts[0])
    if factor is None:
        return None
    return amount * factor


def units_compatible(draft_unit: str | None, claim_unit: str | None) -> bool:
    """A missing unit does not conflict.

    A stated unit may be a subset of the approved unit ("per month" inside
    "per user per month"). It may not name a different unit.
    """

    left = norm_unit(draft_unit)
    right = norm_unit(claim_unit)
    if left is None or right is None:
        return True
    if left == right:
        return True
    return set(left.split()) <= set(right.split())


def bounded_surface(surface: str, text: str) -> bool:
    """True when ``surface`` occurs in ``text`` and is not a piece of a longer number."""

    if not surface:
        return False
    pattern = re.compile(rf"(?<!\d){re.escape(surface)}(?!\d)")
    return pattern.search(text) is not None


def parse_iso_date(surface: str) -> str | None:
    try:
        parsed = date.fromisoformat(surface)
    except ValueError:
        return None
    return parsed.isoformat()


def parse_month_date(surface: str) -> str | None:
    text = surface.strip()
    day_first = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", text)
    month_first = re.fullmatch(r"([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})", text)
    if day_first is not None:
        day = int(day_first.group(1))
        month_name = day_first.group(2)
        year = int(day_first.group(3))
    elif month_first is not None:
        month_name = month_first.group(1)
        day = int(month_first.group(2))
        year = int(month_first.group(3))
    else:
        return None
    month = _MONTHS.get(month_name.lower())
    if month is None:
        return None
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def value_covers_token(token: RiskToken, value: ClaimValue) -> bool:
    """Whether one approved value authorises this risk token."""

    if token.kind == "year" and value.kind == "date" and value.iso and token.amount is not None:
        return value.iso.startswith(f"{int(token.amount):04d}-")
    if token.kind == "date" and value.kind == "date":
        return token.iso is not None and token.iso == value.iso
    if token.kind == "duration" and value.kind == "duration":
        left = duration_minutes(token.amount, token.unit)
        right = duration_minutes(value.amount, value.unit)
        if left is not None and right is not None and abs(left - right) < 1e-6:
            return True
    if token.kind != value.kind:
        return False
    if token.kind == "date":
        return token.iso is not None and token.iso == value.iso
    if token.amount is None or value.amount is None:
        return False
    if canon_amount(token.amount) != canon_amount(value.amount):
        return False
    if token.kind == "currency" and token.currency and value.currency:
        if token.currency != value.currency:
            return False
    return units_compatible(token.unit, value.unit)
