"""Local synthetic account pages. Fictional companies only. No network."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

_ID_RE = re.compile(r"[a-z0-9][a-z0-9-]*\Z")


class AccountError(LookupError):
    """The account id is missing or the page set is not usable."""


@dataclass(frozen=True)
class Page:
    name: str
    url: str
    text: str


@dataclass(frozen=True)
class Account:
    id: str
    company: str
    buyer_name: str
    buyer_title: str
    domain: str
    notice: str
    pages: tuple[Page, ...]

    @property
    def buyer_first(self) -> str:
        return self.buyer_name.split()[0]


def pages_root() -> Path:
    return Path(__file__).resolve().parent / "pages"


def list_account_ids(root: Path | None = None) -> tuple[str, ...]:
    base = pages_root() if root is None else Path(root)
    if not base.is_dir():
        return ()
    found = [path.name for path in sorted(base.iterdir()) if (path / "account.json").is_file()]
    return tuple(found)


def load_account(account_id: str, root: Path | None = None) -> Account:
    if not isinstance(account_id, str) or _ID_RE.fullmatch(account_id) is None:
        raise AccountError(f"invalid account id: {account_id!r}")
    base = (pages_root() if root is None else Path(root)) / account_id
    meta_path = base / "account.json"
    if not meta_path.is_file():
        raise AccountError(f"unknown account: {account_id}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
        raise AccountError("account.json must be an object")
    if meta.get("id") != account_id:
        raise AccountError("account.json id does not match the directory")
    company = _required(meta, "company")
    domain = _required(meta, "domain")
    pages: list[Page] = []
    for path in sorted(base.glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            continue
        pages.append(Page(name=path.stem, url=f"https://{domain}/{path.stem}", text=text))
    if not pages:
        raise AccountError(f"account {account_id} has no pages")
    return Account(
        id=account_id,
        company=company,
        buyer_name=_required(meta, "buyer_name"),
        buyer_title=_required(meta, "buyer_title"),
        domain=domain,
        notice=str(meta.get("notice") or ""),
        pages=tuple(pages),
    )


def _required(meta: dict[str, object], key: str) -> str:
    value = meta.get(key)
    if not isinstance(value, str) or not value.strip():
        raise AccountError(f"account.json missing {key}")
    return value.strip()
