"""Shared types for the Claim Firewall.

The firewall does not touch the network. A sentence is supported only by a
live approved claim or by a human-confirmed clean research quote. An exact
claim can pass on the rules. A paraphrase passes only when the hard checks
and a local entailment model both agree. The model cannot approve alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Verdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    UNSUPPORTED = "UNSUPPORTED"


class DraftStatus(str, Enum):
    SHIPPABLE = "SHIPPABLE"
    BLOCKED = "BLOCKED"


class SourceType(str, Enum):
    APPROVED_CLAIM = "approved_claim"
    RESEARCH = "research"
    NONE = "none"


class SentenceKind(str, Enum):
    CLAIM = "CLAIM"
    NON_CLAIM = "NON_CLAIM"


@dataclass(frozen=True)
class RiskToken:
    """One number, date, absolute, superlative, or named entity in a sentence."""

    kind: str
    surface: str
    norm: str
    start: int
    end: int
    amount: float | None = None
    unit: str | None = None
    iso: str | None = None
    currency: str | None = None


@dataclass(frozen=True)
class Sentence:
    text: str
    start: int
    end: int
    kind: SentenceKind
    non_claim_reason: str | None
    risk_tokens: tuple[RiskToken, ...]
    unsafe_controls: bool = False

    @property
    def entities(self) -> tuple[str, ...]:
        return tuple(token.surface for token in self.risk_tokens if token.kind == "entity")


@dataclass(frozen=True)
class ClaimValue:
    kind: str
    text: str
    amount: float | None = None
    currency: str | None = None
    unit: str | None = None
    iso: str | None = None


@dataclass(frozen=True)
class ApprovedClaim:
    id: str
    text: str
    values: tuple[ClaimValue, ...]
    entities: tuple[str, ...]
    source_url: str
    as_of: str
    attribute: str = ""
    owner: str = ""
    expires: str = ""


@dataclass(frozen=True)
class ApprovedPack:
    name: str
    product: str
    as_of: str
    disclaimer: str
    claims: tuple[ApprovedClaim, ...]

    def lexicon(self) -> tuple[str, ...]:
        names: list[str] = []
        for claim in self.claims:
            names.extend(claim.entities)
        return tuple(dict.fromkeys(names))


@dataclass(frozen=True)
class ResearchFact:
    """A verbatim quote taken from one fetched page.

    ``source_sha256`` is the hash of the whole page, not of the quote.
    ``injection_flagged`` facts are not evidence. A page with any injection
    hit is untrusted as a whole, so every quote from that page is flagged.
    ``human_confirmed`` is required before a web quote can support a sentence.
    """

    fact_id: str
    entity: str
    attribute: str
    quote: str
    source_url: str
    source_sha256: str
    quote_char_span: tuple[int, int]
    injection_flagged: bool = False
    human_confirmed: bool = False


@dataclass(frozen=True)
class Receipt:
    claim_text: str
    verdict: Verdict
    reason: str
    source_type: SourceType
    source_id: str | None
    url: str | None
    quote: str | None
    quote_char_span: tuple[int, int] | None
    source_sha256: str | None
    model: str | None = None
    model_version: str | None = None

    def to_dict(self) -> dict[str, object]:
        span = list(self.quote_char_span) if self.quote_char_span is not None else None
        return {
            "claim_text": self.claim_text,
            "verdict": self.verdict.value,
            "reason": self.reason,
            "source_type": self.source_type.value,
            "source_id": self.source_id,
            "url": self.url,
            "quote": self.quote,
            "quote_char_span": span,
            "source_sha256": self.source_sha256,
            "model": self.model,
            "model_version": self.model_version,
        }


@dataclass(frozen=True)
class PolicyDecision:
    status: DraftStatus
    receipts: tuple[Receipt, ...]
    blocked: tuple[Receipt, ...]
    fail_closed: bool = False
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status.value,
            "fail_closed": self.fail_closed,
            "error": self.error,
            "receipts": [receipt.to_dict() for receipt in self.receipts],
            "blocked": [receipt.to_dict() for receipt in self.blocked],
        }
