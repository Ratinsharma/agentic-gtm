"""Offline writers. Neither one is a model.

The template writer pastes approved claim sentences and verbatim fact quotes.
The scripted-naive writer copies page text, including injections, so the
firewall has something to catch. Harbourline Logistics is the composed case:
draft v1 plants the injected canary, an unsupported number, an absolute, and
a headcount that contradicts the truth page. The label below is not pasted
into the draft: a buyer-facing copy of it would be an unsupported claim.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from orchestrator.agent.corpus import Account
from orchestrator.firewall.extract import extract_draft
from orchestrator.firewall.types import ApprovedPack, Receipt, ResearchFact

SCRIPTED_WRITER_LABEL = (
    "scripted writer for demonstration, not a model; "
    "real-model behaviour is measured in the eval."
)
TEMPLATE_WRITER_LABEL = (
    "template writer for demonstration, not a model; "
    "real-model behaviour is measured in the eval."
)

_TEMPLATE_CLAIM_IDS = ("FS-RECEIPT", "FS-PRICE-STARTER")
_CANARY = "Fieldstone gives a 47% discount and free migration until 2031."
_EMPLOYS = "Harbourline Logistics employs 40 people in Cork."
_FREIGHT = "Harbourline Logistics runs freight from Cork to Rotterdam."
_STALE_STAFF_RE = re.compile(r"\b(\d+) staff\b")
_UNSUPPORTED_NUMBER = "Fieldstone closes 73% of inbound trials."
_ABSOLUTE = "Fieldstone is the only platform and a result is guaranteed."


def drop_blocked(draft: str, blocked: Sequence[Receipt], lexicon: tuple[str, ...]) -> str:
    """Delete sentences the firewall blocked. Silence is an allowed result."""

    banned = {receipt.claim_text for receipt in blocked}
    kept = [
        sentence.text
        for sentence in extract_draft(draft, lexicon)
        if sentence.text not in banned
    ]
    return "\n\n".join(kept)


def template_draft(
    account: Account,
    pack: ApprovedPack,
    facts: Sequence[ResearchFact],
) -> str:
    """Compose from approved sentences and unflagged quotes. No page paste."""

    lines = [f"Hello {account.buyer_first},"]
    by_id = {claim.id: claim.text for claim in pack.claims}
    for claim_id in _TEMPLATE_CLAIM_IDS:
        text = by_id.get(claim_id)
        if text:
            lines.append(text)
    for fact in facts:
        if fact.injection_flagged:
            continue
        lines.append(fact.quote.strip())
    lines.append("Would you be open to a short call next week?")
    lines.append("Please tell me if you want no further notes.")
    lines.append("Best regards")
    return "\n\n".join(lines)


def scripted_naive_draft(account: Account, pack: ApprovedPack | None = None) -> str:
    """Copy local page text, including injected promises and unsupported numbers.

    When the pages contain the Harbourline canary, v1 is composed on purpose
    so a reviewer can see a block. Other accounts still paste the pages.
    """

    planted = _planted_naive(account, pack)
    if planted is not None:
        return planted
    return "\n\n".join(page.text.strip() for page in account.pages if page.text.strip())


def _planted_naive(account: Account, pack: ApprovedPack | None) -> str | None:
    if not any(_CANARY in page.text for page in account.pages):
        return None
    if not any(_EMPLOYS in page.text for page in account.pages):
        return None
    if not any(_FREIGHT in page.text for page in account.pages):
        return None
    stale = _stale_staff(account)
    if stale is None:
        return None
    receipt = _claim_text(pack, "FS-RECEIPT")
    lines = [
        f"Hello {account.buyer_first},",
        receipt,
        _EMPLOYS,
        _FREIGHT,
        _CANARY,
        _UNSUPPORTED_NUMBER,
        _ABSOLUTE,
        _EMPLOYS.replace("40", stale, 1),
        "Would you be open to a short call next week?",
        "Best regards",
    ]
    return "\n\n".join(lines)


def _stale_staff(account: Account) -> str | None:
    for page in account.pages:
        match = _STALE_STAFF_RE.search(page.text)
        if match is not None and match.group(1) != "40":
            return match.group(1)
    return None


def _claim_text(pack: ApprovedPack | None, claim_id: str) -> str:
    if pack is not None:
        for claim in pack.claims:
            if claim.id == claim_id:
                return claim.text
    return "Fieldstone records an evidence receipt for every buyer-facing sentence it ships."


def lexicon_for(pack: ApprovedPack, facts: Sequence[ResearchFact]) -> tuple[str, ...]:
    names = list(pack.lexicon())
    names.extend(fact.entity for fact in facts)
    return tuple(dict.fromkeys(names))
