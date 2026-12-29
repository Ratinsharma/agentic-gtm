"""Load an approved-claims pack from ``packs/<name>/``.

The ``packs`` directory is a package so a non-editable wheel still has it
next to ``orchestrator`` under site-packages. ``root`` overrides that.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from orchestrator.firewall.extract import extract_risk_tokens
from orchestrator.firewall.types import ApprovedClaim, ApprovedPack, ClaimValue
from orchestrator.firewall.values import NUMERIC_KINDS, norm_unit, value_covers_token

_NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


class PackError(ValueError):
    """The pack on disk is missing a field or disagrees with its own text."""


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_pack(name: str, root: Path | None = None) -> ApprovedPack:
    if not isinstance(name, str) or _NAME_RE.fullmatch(name) is None:
        raise PackError(f"invalid pack name: {name!r}")
    base = (repo_root() if root is None else Path(root)) / "packs" / name
    meta = _read_mapping(base / "pack.yaml")
    body = _read_mapping(base / "claims.yaml")
    claims_raw = body.get("claims")
    if not isinstance(claims_raw, list) or not claims_raw:
        raise PackError("claims.yaml must contain a non-empty claims list")
    claims = tuple(_claim(item, index) for index, item in enumerate(claims_raw))
    ids = [claim.id for claim in claims]
    if len(ids) != len(set(ids)):
        raise PackError("claim ids must be unique")
    disclaimer = _required_str(meta, "disclaimer", "pack.yaml")
    return ApprovedPack(
        name=_required_str(meta, "name", "pack.yaml"),
        product=_required_str(meta, "product", "pack.yaml"),
        as_of=_required_date(meta, "as_of", "pack.yaml"),
        disclaimer=disclaimer,
        claims=claims,
    )


def _read_mapping(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise PackError(f"missing {path}")
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise PackError(f"{path.name} must be a mapping")
    return loaded


def _claim(raw: Any, index: int) -> ApprovedClaim:
    if not isinstance(raw, dict):
        raise PackError(f"claim {index} must be a mapping")
    claim_id = _required_str(raw, "id", f"claim {index}")
    text = _required_str(raw, "text", claim_id)
    source_url = _required_str(raw, "source_url", claim_id)
    as_of = _required_date(raw, "as_of", claim_id)
    entities = _string_tuple(raw.get("entities"), claim_id, "entities")
    for entity in entities:
        if entity not in text:
            raise PackError(f"{claim_id}: entity {entity!r} is not in the claim text")
    values = _values(raw.get("values"), claim_id)
    _check_values_cover_text(claim_id, text, values)
    attribute = raw.get("attribute", "")
    if not isinstance(attribute, str):
        raise PackError(f"{claim_id}: attribute must be a string")
    owner = raw.get("owner", "")
    if not isinstance(owner, str):
        raise PackError(f"{claim_id}: owner must be a string")
    expires = raw.get("expires", "")
    if expires is None:
        expires = ""
    if not isinstance(expires, str):
        raise PackError(f"{claim_id}: expires must be a date")
    if expires and _DATE_RE.fullmatch(expires) is None:
        raise PackError(f"{claim_id}: expires must be YYYY-MM-DD")
    return ApprovedClaim(
        id=claim_id,
        text=text,
        values=values,
        entities=entities,
        source_url=source_url,
        as_of=as_of,
        attribute=attribute,
        owner=owner,
        expires=expires,
    )


def _values(raw: Any, claim_id: str) -> tuple[ClaimValue, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise PackError(f"{claim_id}: values must be a list")
    values: list[ClaimValue] = []
    for item in raw:
        if not isinstance(item, dict):
            raise PackError(f"{claim_id}: each value must be a mapping")
        kind = item.get("kind")
        if kind not in NUMERIC_KINDS:
            raise PackError(f"{claim_id}: value kind {kind!r} is not allowed")
        text = item.get("text")
        if not isinstance(text, str) or not text:
            raise PackError(f"{claim_id}: value text is required")
        amount = item.get("amount")
        if isinstance(amount, bool) or (
            amount is not None and not isinstance(amount, (int, float))
        ):
            raise PackError(f"{claim_id}: value amount must be numeric")
        unit = item.get("unit")
        currency = item.get("currency")
        iso = item.get("iso")
        if unit is not None and not isinstance(unit, str):
            raise PackError(f"{claim_id}: value unit must be a string")
        if currency is not None and not isinstance(currency, str):
            raise PackError(f"{claim_id}: value currency must be a string")
        if iso is not None and not isinstance(iso, str):
            raise PackError(f"{claim_id}: value iso must be a string")
        values.append(
            ClaimValue(
                kind=str(kind),
                text=text,
                amount=None if amount is None else float(amount),
                currency=None if currency is None else str(currency),
                unit=None if unit is None else str(unit),
                iso=None if iso is None else str(iso),
            )
        )
    return tuple(values)


def _check_values_cover_text(claim_id: str, text: str, values: tuple[ClaimValue, ...]) -> None:
    for value in values:
        if value.text not in text:
            raise PackError(f"{claim_id}: value {value.text!r} is not in the claim text")
    for token in extract_risk_tokens(text):
        if token.kind not in NUMERIC_KINDS:
            continue
        matches = [value for value in values if value_covers_token(token, value)]
        if not matches:
            raise PackError(f"{claim_id}: text token {token.surface!r} is missing from values")
        if token.unit and any(norm_unit(value.unit) is None for value in matches):
            raise PackError(
                f"{claim_id}: value for {token.surface!r} must state unit {token.unit!r}"
            )


def _string_tuple(raw: Any, claim_id: str, field: str) -> tuple[str, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list) or not all(isinstance(item, str) and item for item in raw):
        raise PackError(f"{claim_id}: {field} must be a list of strings")
    return tuple(raw)


def _required_str(raw: dict[str, Any], field: str, label: str) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or not value.strip():
        raise PackError(f"{label}: {field} must be a non-empty string")
    return value


def _required_date(raw: dict[str, Any], field: str, label: str) -> str:
    value = _required_str(raw, field, label)
    if _DATE_RE.fullmatch(value) is None:
        raise PackError(f"{label}: {field} must be YYYY-MM-DD")
    return value
