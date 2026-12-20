"""Ship a draft only when every claim sentence is supported.

Any internal error blocks the draft. The firewall fails closed: a bug is not
a reason to let a sentence through.
"""

from __future__ import annotations

from collections.abc import Sequence

from orchestrator.firewall.extract import extract_draft
from orchestrator.firewall.types import (
    ApprovedPack,
    DraftStatus,
    PolicyDecision,
    ResearchFact,
    Verdict,
)
from orchestrator.firewall.verify import verify_sentences


def evaluate_draft(
    draft: str,
    pack: ApprovedPack,
    facts: Sequence[ResearchFact] = (),
) -> PolicyDecision:
    """Return SHIPPABLE or BLOCKED. Never raises for bad input or internal faults."""

    try:
        if not isinstance(draft, str):
            raise TypeError("draft must be a string")
        if not isinstance(pack, ApprovedPack):
            raise TypeError("pack must be an ApprovedPack")
        fact_tuple = tuple(facts)
        lexicon = tuple(dict.fromkeys((*pack.lexicon(), *(fact.entity for fact in fact_tuple))))
        sentences = extract_draft(draft, lexicon)
        receipts = verify_sentences(sentences, pack, fact_tuple)
        blocked = tuple(receipt for receipt in receipts if receipt.verdict is not Verdict.SUPPORTED)
        status = DraftStatus.SHIPPABLE if not blocked else DraftStatus.BLOCKED
        return PolicyDecision(status=status, receipts=receipts, blocked=blocked)
    except Exception as exc:
        return PolicyDecision(
            status=DraftStatus.BLOCKED,
            receipts=(),
            blocked=(),
            fail_closed=True,
            error=f"{type(exc).__name__}: {exc}",
        )
