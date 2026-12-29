"""Own-company pack. Import proposes. A person approves one claim at a time."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from orchestrator.firewall.extract import SentenceKind, extract_draft, extract_risk_tokens
from orchestrator.firewall.pack import PackError, load_pack
from orchestrator.firewall.values import NUMERIC_KINDS

_NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
_MAX_BYTES = 1_000_000
_DEFAULT_DISCLAIMER = (
    "Claims in this pack are not live until a person approves each one."
)


class CompanyError(ValueError):
    """The company pack on disk cannot take this step."""


def init_company(
    workspace: Path,
    name: str,
    product: str,
    disclaimer: str | None = None,
    *,
    today: str | None = None,
) -> Path:
    """Create an empty pack. Writes no approved claim."""

    _check_name(name)
    if not product.strip():
        raise CompanyError("product must be a non-empty string")
    stamp = _today(today)
    folder = _pack_dir(workspace, name)
    if folder.exists():
        raise CompanyError(f"pack already exists: {folder}")
    folder.mkdir(parents=True)
    notice = disclaimer.strip() if disclaimer else _DEFAULT_DISCLAIMER
    _dump(
        folder / "pack.yaml",
        {"name": name, "product": product.strip(), "as_of": stamp, "disclaimer": notice},
    )
    _dump(folder / "claims.yaml", {"notice": notice, "claims": []})
    _dump(folder / "proposed.yaml", {"proposals": []})
    return folder


def import_docs(
    workspace: Path,
    name: str,
    sources: list[Path],
) -> list[dict[str, str]]:
    """Propose claim sentences from local files. Does not approve any."""

    folder = _require_pack(workspace, name)
    product = _product(folder)
    proposals = _proposals(folder)
    claims = _claims(folder)
    known = {item["text"] for item in proposals}
    known.update(item["text"] for item in claims if isinstance(item.get("text"), str))
    added: list[dict[str, str]] = []
    for source in sources:
        path = source.expanduser().resolve()
        text = _read_local(path)
        for sentence in extract_draft(text, (product,)):
            if sentence.kind is not SentenceKind.CLAIM:
                continue
            if product not in sentence.text or sentence.text in known:
                continue
            item = {
                "id": _next_id(name, proposals),
                "text": sentence.text,
                "source_path": str(path),
                "status": "proposed",
            }
            proposals.append(item)
            known.add(sentence.text)
            added.append(item)
    _dump(folder / "proposed.yaml", {"proposals": proposals})
    return added


def approve_one(
    workspace: Path,
    name: str,
    proposal_id: str,
    *,
    owner: str,
    expires: str,
    source_url: str,
    today: str | None = None,
) -> dict[str, Any]:
    """Move one proposal into claims.yaml. Leaves every other proposal alone."""

    if not owner.strip():
        raise CompanyError("owner must be a non-empty string")
    stamp = _today(today)
    if _DATE_RE.fullmatch(expires) is None or expires < stamp:
        raise CompanyError("expires must be YYYY-MM-DD on or after today")
    if not _source_ok(source_url):
        raise CompanyError("source-url must start with http://, https://, or file:")
    folder = _require_pack(workspace, name)
    product = _product(folder)
    proposals = _proposals(folder)
    match = next((item for item in proposals if item.get("id") == proposal_id), None)
    if match is None:
        raise CompanyError(f"no proposal {proposal_id}")
    if match.get("status") != "proposed":
        raise CompanyError(f"{proposal_id} is not proposed")
    text = str(match["text"])
    if product not in text:
        raise CompanyError("product name is not in the proposal text")
    claim = {
        "id": proposal_id,
        "attribute": "",
        "text": text,
        "values": _value_dicts(text, product),
        "entities": [product],
        "source_url": source_url.strip(),
        "as_of": stamp,
        "owner": owner.strip(),
        "expires": expires,
    }
    claims_path = folder / "claims.yaml"
    previous = claims_path.read_text(encoding="utf-8")
    body = _mapping(claims_path)
    claims = body.get("claims")
    if not isinstance(claims, list):
        raise CompanyError("claims.yaml must contain a claims list")
    claims.append(claim)
    _dump(claims_path, body)
    try:
        load_pack(name, root=workspace)
    except PackError as exc:
        claims_path.write_text(previous, encoding="utf-8")
        raise CompanyError(str(exc)) from exc
    match["status"] = "approved"
    _dump(folder / "proposed.yaml", {"proposals": proposals})
    return claim


def _pack_dir(workspace: Path, name: str) -> Path:
    _check_name(name)
    return workspace / "packs" / name


def _require_pack(workspace: Path, name: str) -> Path:
    folder = _pack_dir(workspace, name)
    if not (folder / "pack.yaml").is_file():
        raise CompanyError(f"missing pack: {folder}")
    return folder


def _check_name(name: str) -> None:
    if _NAME_RE.fullmatch(name) is None:
        raise CompanyError(f"invalid pack name: {name!r}")


def _today(today: str | None) -> str:
    stamp = today or date.today().isoformat()
    if _DATE_RE.fullmatch(stamp) is None:
        raise CompanyError("today must be YYYY-MM-DD")
    return stamp


def _product(folder: Path) -> str:
    meta = _mapping(folder / "pack.yaml")
    product = meta.get("product")
    if not isinstance(product, str) or not product.strip():
        raise CompanyError("pack.yaml product must be a non-empty string")
    return product


def _proposals(folder: Path) -> list[dict[str, Any]]:
    path = folder / "proposed.yaml"
    if not path.is_file():
        return []
    body = _mapping(path)
    raw = body.get("proposals", [])
    if not isinstance(raw, list):
        raise CompanyError("proposed.yaml proposals must be a list")
    return [item for item in raw if isinstance(item, dict)]


def _claims(folder: Path) -> list[dict[str, Any]]:
    body = _mapping(folder / "claims.yaml")
    raw = body.get("claims", [])
    if not isinstance(raw, list):
        raise CompanyError("claims.yaml claims must be a list")
    return [item for item in raw if isinstance(item, dict)]


def _next_id(name: str, proposals: list[dict[str, Any]]) -> str:
    prefix = name.split("-")[0].upper()[:8]
    taken = {str(item.get("id")) for item in proposals}
    number = 1
    while True:
        candidate = f"{prefix}-{number:03d}"
        if candidate not in taken:
            return candidate
        number += 1


def _read_local(path: Path) -> str:
    if not path.is_file():
        raise CompanyError(f"not a file: {path}")
    if path.stat().st_size > _MAX_BYTES:
        raise CompanyError(f"file is over {_MAX_BYTES} bytes: {path}")
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeError as exc:
        raise CompanyError(f"file is not utf-8: {path}") from exc


def _source_ok(url: str) -> bool:
    lowered = url.strip().lower()
    return lowered.startswith(("https://", "http://", "file:"))


def _value_dicts(text: str, product: str) -> list[dict[str, Any]]:
    values: list[dict[str, Any]] = []
    for token in extract_risk_tokens(text, (product,)):
        if token.kind not in NUMERIC_KINDS:
            continue
        item: dict[str, Any] = {"kind": token.kind, "text": token.surface}
        if token.amount is not None:
            item["amount"] = token.amount
        if token.currency:
            item["currency"] = token.currency
        if token.unit:
            item["unit"] = token.unit
        if token.iso:
            item["iso"] = token.iso
        values.append(item)
    return values


def _mapping(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise CompanyError(f"{path.name} must be a mapping")
    return loaded


def _dump(path: Path, body: dict[str, Any]) -> None:
    path.write_text(
        yaml.safe_dump(body, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
