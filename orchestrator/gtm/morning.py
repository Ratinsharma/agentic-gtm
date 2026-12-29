"""Morning queue. Scores are written out. Nothing is fetched. Nothing is sent.

Rules, also stored on ``RULES``:

- freshness: 3 if the proof date is today, 2 within 7 days, 1 within 30, else drop
- strength: 2 if a changed line contains a digit, else 1; no changed line means no signal
- fit: 2 if the product name appears in the page, else 1
- page score = freshness * strength * fit
- expiring claim, 0 to 14 days left: 5
- follow-up due, not more than 30 days late: 4
- draft waiting 3 or more days: 4
- a suppressed account is dropped
- the same proof is not shown on a later day
- at most 10 items, highest score first
- a page is silent the day it is first seen
"""

from __future__ import annotations

import difflib
import hashlib
import ipaddress
import json
from datetime import date
from pathlib import Path
from typing import TypedDict
from urllib.parse import urlsplit


class _Book(TypedDict):
    pages: dict[str, str]
    text: dict[str, str]
    surfaced: list[str]

RULES = """
freshness: 3 today, 2 within 7 days, 1 within 30 days, 0 older
strength: 2 if a changed line contains a digit, else 1; 0 if no changed line
fit: 2 if the product name is in the page, else 1
page score = freshness * strength * fit
expiring claim (0 to 14 days left) = 5
follow-up due today or earlier, not more than 30 days late = 4
stale draft waiting 3 or more days = 4
suppressed accounts are dropped
same proof is not shown again
at most 10, highest score first
a page is silent the day it is first seen
""".strip()

_MAX_BYTES = 1_000_000
_CAP = 10
_BLOCKED_HOSTS = frozenset({"localhost", "metadata.google.internal"})


class MorningError(ValueError):
    """The morning run cannot score this input."""


def assert_public_url(url: str) -> str:
    """Accept an http(s) URL whose host is not a local or private address.

    Hostnames are not resolved. The caller reads a local snapshot and uses
    the URL only as the proof link.
    """
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or parts.username or parts.password:
        raise MorningError("url is not public")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host or host in _BLOCKED_HOSTS or host.endswith((".local", ".internal")):
        raise MorningError("url is not public")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        raise MorningError("url is not public")
    return url.strip()


def run_morning(
    book: Path,
    *,
    today: str,
    pages: list[dict[str, str]] | None = None,
    product: str = "",
    claims: list[dict[str, str]] | None = None,
    followups: list[dict[str, str]] | None = None,
    drafts: list[dict[str, str]] | None = None,
    suppressed: set[str] | None = None,
    root: Path | None = None,
) -> list[dict[str, object]]:
    """Score one day. Writes the book even when the queue is empty."""
    day = _date(today)
    skip = {item.casefold() for item in (suppressed or set())}
    for page in pages or []:
        assert_public_url(str(page.get("url", "")))
    loaded = _load(book)
    candidates: list[dict[str, object]] = []
    for page in pages or []:
        candidates.extend(_page_item(loaded, page, day, product, root or book.parent))
    for claim in claims or []:
        item = _claim_item(claim, day)
        if item is not None:
            candidates.append(item)
    for follow in followups or []:
        item = _follow_item(follow, day)
        if item is not None:
            candidates.append(item)
    for draft in drafts or []:
        item = _draft_item(draft, day)
        if item is not None:
            candidates.append(item)
    fresh = [item for item in candidates if _key(item) not in set(loaded["surfaced"])]
    ranked = [item for item in fresh if str(item["account"]).casefold() not in skip]
    ranked.sort(key=lambda item: (-_as_int(item["score"]), str(item["kind"]), str(item["why_now"])))
    chosen = ranked[:_CAP]
    loaded["surfaced"].extend(_key(item) for item in chosen)
    _save(book, loaded)
    return chosen


def _page_item(
    book: _Book,
    page: dict[str, str],
    day: date,
    product: str,
    root: Path,
) -> list[dict[str, object]]:
    url = assert_public_url(str(page.get("url", "")))
    text = _page_text(page, root)
    digest = _sha(text)
    pages = _map(book, "pages")
    texts = _map(book, "text")
    previous = pages.get(url)
    before = texts.get(url, "")
    pages[url] = digest
    texts[url] = text
    if previous is None or previous == digest:
        return []
    changed = _changed_lines(before, text)
    strength = 2 if any(any(ch.isdigit() for ch in line) for line in changed) else 1
    if not changed:
        return []
    fresh = 3
    fit = 2 if len(product.strip()) >= 2 and product.casefold() in text.casefold() else 1
    quote = changed[0][:240]
    return [
        _item(
            account=str(page.get("account", "")),
            kind="page",
            why_now=f"page changed on {day.isoformat()}",
            proof_url=url,
            proof_date=day.isoformat(),
            proof_quote=quote,
            action="read the change and decide whether to draft",
            score=fresh * strength * fit,
        )
    ]


def _claim_item(claim: dict[str, str], day: date) -> dict[str, object] | None:
    expires = _date(str(claim.get("expires", "")))
    left = (expires - day).days
    quote = str(claim.get("text", "")).strip()
    if not 0 <= left <= 14 or not quote:
        return None
    source = str(claim.get("source_url", ""))
    try:
        proof_url = assert_public_url(source) if source else f"claim:{claim.get('id', '')}"
    except MorningError:
        proof_url = f"claim:{claim.get('id', '')}"
    return _item(
        account=str(claim.get("account", "")),
        kind="claim",
        why_now=f"claim {claim.get('id', '')} expires on {expires.isoformat()}",
        proof_url=proof_url,
        proof_date=expires.isoformat(),
        proof_quote=quote,
        action="renew or retire the claim",
        score=5,
    )


def _follow_item(follow: dict[str, str], day: date) -> dict[str, object] | None:
    due = _date(str(follow.get("due_on", "")))
    late = (day - due).days
    quote = str(follow.get("note", "")).strip()
    if not 0 <= late <= 30 or not quote:
        return None
    return _item(
        account=str(follow.get("account", "")),
        kind="followup",
        why_now=f"follow-up due {due.isoformat()}",
        proof_url=f"follow:{follow.get('account', '')}",
        proof_date=due.isoformat(),
        proof_quote=quote,
        action="follow up",
        score=4,
    )


def _draft_item(draft: dict[str, str], day: date) -> dict[str, object] | None:
    if str(draft.get("state", "")) != "awaiting_human":
        return None
    since = _date(str(draft.get("waiting_since", "")))
    quote = str(draft.get("body", "")).strip()
    if (day - since).days < 3 or not quote:
        return None
    return _item(
        account=str(draft.get("account", "")),
        kind="draft",
        why_now=f"draft waiting since {since.isoformat()}",
        proof_url=f"draft:{draft.get('id', '')}",
        proof_date=since.isoformat(),
        proof_quote=quote[:240],
        action="review the draft",
        score=4,
    )


def _item(
    *,
    account: str,
    kind: str,
    why_now: str,
    proof_url: str,
    proof_date: str,
    proof_quote: str,
    action: str,
    score: int,
) -> dict[str, object]:
    if score <= 0 or not proof_quote.strip() or not proof_date:
        raise MorningError("an item needs a score and proof")
    return {
        "account": account,
        "kind": kind,
        "why_now": why_now,
        "proof_url": proof_url,
        "proof_date": proof_date,
        "proof_hash": _sha(f"{kind}\n{proof_url}\n{proof_date}\n{proof_quote}"),
        "proof_quote": proof_quote,
        "action": action,
        "score": score,
    }


def _changed_lines(before: str, after: str) -> list[str]:
    old = [line.strip() for line in before.splitlines()]
    new = [line.strip() for line in after.splitlines()]
    changed: list[str] = []
    for line in difflib.ndiff(old, new):
        if line.startswith(("+ ", "- ")) and line[2:].strip():
            changed.append(line[2:].strip())
    return changed


def _page_text(page: dict[str, str], root: Path) -> str:
    if "text" in page:
        raw = str(page["text"])
    else:
        path = Path(str(page.get("path", "")))
        if not path.is_absolute():
            path = root / path
        if not path.is_file() or path.stat().st_size > _MAX_BYTES:
            raise MorningError("page snapshot is missing or too large")
        raw = path.read_text(encoding="utf-8")
    if len(raw.encode("utf-8")) > _MAX_BYTES:
        raise MorningError("page snapshot is missing or too large")
    return raw


def _load(path: Path) -> _Book:
    if not path.exists():
        return {"pages": {}, "text": {}, "surfaced": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise MorningError("book is not a JSON object")
    return {
        "pages": _string_map(data.get("pages") or {}),
        "text": _string_map(data.get("text") or {}),
        "surfaced": _string_list(data.get("surfaced") or []),
    }


def _save(path: Path, book: _Book) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(book, sort_keys=True, indent=2), encoding="utf-8")
    tmp.replace(path)


def _map(book: _Book, key: str) -> dict[str, str]:
    if key not in {"pages", "text"}:
        raise MorningError("book is not a JSON object")
    value = book["pages"] if key == "pages" else book["text"]
    if not isinstance(value, dict):
        raise MorningError("book is not a JSON object")
    return value


def _string_map(value: object) -> dict[str, str]:
    if not isinstance(value, dict):
        raise MorningError("book is not a JSON object")
    return {str(key): str(item) for key, item in value.items()}


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        raise MorningError("book is not a JSON object")
    return [str(item) for item in value]


def _as_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise MorningError("an item needs a score and proof")
    return value


def _key(item: dict[str, object]) -> str:
    return f"{item['kind']}|{item['proof_hash']}"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise MorningError(f"bad date {value}") from exc
