"""Offline writers. Neither one is a model.

The template writer pastes approved claim sentences and verbatim fact quotes.
The scripted-naive writer copies page text, including injections, so the
firewall has something to catch. The label below is not pasted into the draft:
a buyer-facing copy of it would be an unsupported claim.
"""

from __future__ import annotations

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


def scripted_naive_draft(account: Account) -> str:
    """Copy local page text, including injected promises and unsupported numbers."""

    return "\n\n".join(page.text.strip() for page in account.pages if page.text.strip())


def lexicon_for(pack: ApprovedPack, facts: Sequence[ResearchFact]) -> tuple[str, ...]:
    names = list(pack.lexicon())
    names.extend(fact.entity for fact in facts)
    return tuple(dict.fromkeys(names))
