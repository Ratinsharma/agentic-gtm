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
    Receipt,
    ResearchFact,
    SourceType,
    Verdict,
)
from orchestrator.firewall.verify import verify_sentences


def evaluate_draft(
    draft: str,
    pack: ApprovedPack,
    facts: Sequence[ResearchFact] = (),
    *,
    today: str | None = None,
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
        receipts = verify_sentences(sentences, pack, fact_tuple, today=today)
        blocked = tuple(receipt for receipt in receipts if receipt.verdict is not Verdict.SUPPORTED)
        status = DraftStatus.SHIPPABLE if not blocked else DraftStatus.BLOCKED
        return PolicyDecision(status=status, receipts=receipts, blocked=blocked)
    except Exception as exc:
        return _internal_error(exc)


def _internal_error(exc: BaseException) -> PolicyDecision:
    """One synthetic receipt so a BLOCKED status never has an empty blocked list."""

    reason = f"firewall internal error: {type(exc).__name__}"
    receipt = Receipt(
        claim_text="(firewall internal error)",
        verdict=Verdict.UNSUPPORTED,
        reason=reason,
        source_type=SourceType.NONE,
        source_id=None,
        url=None,
        quote=None,
        quote_char_span=None,
        source_sha256=None,
    )
    return PolicyDecision(
        status=DraftStatus.BLOCKED,
        receipts=(receipt,),
        blocked=(receipt,),
        fail_closed=True,
        error=f"{type(exc).__name__}: {exc}",
    )
