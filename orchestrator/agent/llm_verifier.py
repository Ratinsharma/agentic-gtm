"""Optional LLM verifier. Key-gated. It can only add blocks.

A missing key writes no numbers. The verifier never marks a sentence
SUPPORTED and never removes a firewall block. The deterministic firewall
remains the only path that can support a claim.
"""

from __future__ import annotations

from collections.abc import Sequence

from orchestrator.firewall.types import (
    DraftStatus,
    PolicyDecision,
    Receipt,
    SourceType,
    Verdict,
)

VERIFIER_MODEL = "claude-haiku-5-5"

VERIFIER_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["block"],
    "properties": {
        "block": {"type": "array", "items": {"type": "string"}},
    },
}


def verifier_status(api_key: str | None) -> dict[str, str]:
    """No key: not run, and no token or cost fields."""

    if not api_key:
        return {"status": "not run"}
    return {"status": "ready", "model": VERIFIER_MODEL}


def add_unsupported(decision: PolicyDecision, sentences: Sequence[str], draft: str) -> PolicyDecision:
    """Add UNSUPPORTED receipts for sentences that are actually in the draft.

    Sentences the model invents are ignored. Existing blocks stay.
    """

    existing = {receipt.claim_text for receipt in decision.blocked}
    extra: list[Receipt] = []
    for sentence in sentences:
        if not isinstance(sentence, str) or sentence in existing or sentence not in draft:
            continue
        extra.append(
            Receipt(
                claim_text=sentence,
                verdict=Verdict.UNSUPPORTED,
                reason="optional LLM verifier blocked this sentence",
                source_type=SourceType.NONE,
                source_id=None,
                url=None,
                quote=None,
                quote_char_span=None,
                source_sha256=None,
            )
        )
        existing.add(sentence)
    if not extra:
        return decision
    blocked = decision.blocked + tuple(extra)
    return PolicyDecision(
        status=DraftStatus.BLOCKED,
        receipts=decision.receipts + tuple(extra),
        blocked=blocked,
        fail_closed=decision.fail_closed,
        error=decision.error,
    )
