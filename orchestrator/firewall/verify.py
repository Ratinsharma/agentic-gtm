"""Lexical verdicts for claim sentences.

Support needs every risk token to sit in one approved claim, plus a Jaccard
overlap at or above ``LEXICAL_JACCARD_MIN``. A number or date that disagrees
with the single best-aligned claim is CONTRADICTED. Research quotes support
only when every risk token is verbatim in the quote and the quote was not
flagged by the injection guard.

The thresholds are part of the contract. Tests pin them.
"""

from __future__ import annotations

import re
from functools import lru_cache

from orchestrator.firewall.extract import extract_risk_tokens
from orchestrator.firewall.facts import sha256_text
from orchestrator.firewall.types import (
    ApprovedClaim,
    ApprovedPack,
    Receipt,
    ResearchFact,
    RiskToken,
    Sentence,
    SentenceKind,
    SourceType,
    Verdict,
)
from orchestrator.firewall.values import NUMERIC_KINDS, bounded_surface, value_covers_token

LEXICAL_JACCARD_MIN = 0.55
ALIGN_RECALL_MIN = 0.80
ALIGN_MARGIN = 0.10
RESEARCH_RECALL_MIN = 0.72

_STOP = frozenset(
    "a an the of to and or for in on with is are be this that our your we it as at by from "
    "was were".split()
)
_SHA256_RE = re.compile(r"[a-f0-9]{64}\Z")


def lexical_jaccard(left: str, right: str) -> float:
    """Jaccard overlap of content tokens, including numbers. This is the support gate."""

    return _jaccard(
        _content_tokens(left, drop_numeric=False),
        _content_tokens(right, drop_numeric=False),
    )


def verify_sentences(
    sentences: tuple[Sentence, ...] | list[Sentence],
    pack: ApprovedPack,
    facts: tuple[ResearchFact, ...] | list[ResearchFact] = (),
) -> tuple[Receipt, ...]:
    receipts: list[Receipt] = []
    for sentence in sentences:
        if sentence.kind is not SentenceKind.CLAIM:
            continue
        receipts.append(verify_claim(sentence, pack, facts))
    return tuple(receipts)


def verify_claim(
    sentence: Sentence,
    pack: ApprovedPack,
    facts: tuple[ResearchFact, ...] | list[ResearchFact] = (),
) -> Receipt:
    supported = _best_support(sentence, pack)
    if supported is not None:
        claim, score = supported
        return _approved_receipt(
            sentence,
            claim,
            Verdict.SUPPORTED,
            f"every risk token is in {claim.id}; lexical Jaccard {score:.2f}",
        )

    conflict = _best_conflict(sentence, pack)
    if conflict is not None:
        return _approved_receipt(
            sentence,
            conflict,
            Verdict.CONTRADICTED,
            f"number or date conflicts with {conflict.id}",
        )

    research = _research_verdict(sentence, tuple(facts))
    if research is not None:
        return research

    return Receipt(
        claim_text=sentence.text,
        verdict=Verdict.UNSUPPORTED,
        reason="no approved claim or unflagged research quote supports this sentence",
        source_type=SourceType.NONE,
        source_id=None,
        url=None,
        quote=None,
        quote_char_span=None,
        source_sha256=None,
    )


def _best_support(
    sentence: Sentence, pack: ApprovedPack
) -> tuple[ApprovedClaim, float] | None:
    best: tuple[ApprovedClaim, float] | None = None
    for claim in pack.claims:
        ok, score = _claim_supports(sentence, claim)
        if not ok:
            continue
        if best is None or score > best[1] or (score == best[1] and claim.id < best[0].id):
            best = (claim, score)
    return best


def _claim_supports(sentence: Sentence, claim: ApprovedClaim) -> tuple[bool, float]:
    if any(not _token_covered(token, claim) for token in sentence.risk_tokens):
        return False, 0.0
    score = lexical_jaccard(sentence.text, claim.text)
    return score >= LEXICAL_JACCARD_MIN, score


def _best_conflict(sentence: Sentence, pack: ApprovedPack) -> ApprovedClaim | None:
    ranked: list[tuple[float, str, ApprovedClaim]] = []
    draft_tokens = _content_tokens(sentence.text, drop_numeric=True)
    for claim in pack.claims:
        recall = _recall(draft_tokens, _content_tokens(claim.text, drop_numeric=True))
        ranked.append((recall, claim.id, claim))
    if not ranked:
        return None
    ranked.sort(key=lambda item: (-item[0], item[1]))
    best_score, _, best_claim = ranked[0]
    if best_score < ALIGN_RECALL_MIN:
        return None
    if len(ranked) > 1 and best_score - ranked[1][0] < ALIGN_MARGIN:
        return None
    if not _numeric_conflict(sentence, best_claim):
        return None
    return best_claim


def _numeric_conflict(sentence: Sentence, claim: ApprovedClaim) -> bool:
    numeric = [token for token in sentence.risk_tokens if token.kind in NUMERIC_KINDS]
    if not numeric:
        return False
    if not claim.values and not any(char.isdigit() for char in claim.text):
        return False
    return any(not _numeric_covered(token, claim) for token in numeric)


def _token_covered(token: RiskToken, claim: ApprovedClaim) -> bool:
    if token.kind == "absolute":
        return token.norm in _absolute_norms(claim.text)
    if token.kind == "entity":
        if token.surface in claim.text:
            return True
        return any(token.surface.lower() == entity.lower() for entity in claim.entities)
    return _numeric_covered(token, claim)


def _numeric_covered(token: RiskToken, claim: ApprovedClaim) -> bool:
    if any(value_covers_token(token, value) for value in claim.values):
        return True
    return bounded_surface(token.surface, claim.text)


@lru_cache(maxsize=256)
def _absolute_norms(text: str) -> frozenset[str]:
    return frozenset(
        token.norm for token in extract_risk_tokens(text) if token.kind == "absolute"
    )


def _research_verdict(
    sentence: Sentence, facts: tuple[ResearchFact, ...]
) -> Receipt | None:
    support: tuple[float, ResearchFact] | None = None
    conflict: tuple[float, ResearchFact] | None = None
    for fact in facts:
        if not _fact_usable(fact):
            continue
        if fact.entity not in sentence.text or fact.entity not in fact.quote:
            continue
        recall_all = _recall(
            _content_tokens(sentence.text, drop_numeric=False),
            _content_tokens(fact.quote, drop_numeric=False),
        )
        recall_words = _recall(
            _content_tokens(sentence.text, drop_numeric=True),
            _content_tokens(fact.quote, drop_numeric=True),
        )
        verbatim = bool(sentence.risk_tokens) and all(
            _verbatim(token, fact.quote) for token in sentence.risk_tokens
        )
        if verbatim and recall_all >= RESEARCH_RECALL_MIN and (
            support is None or recall_all > support[0]
        ):
            support = (recall_all, fact)
        if _research_conflict(sentence, fact, recall_words) and (
            conflict is None or recall_words > conflict[0]
        ):
            conflict = (recall_words, fact)

    if support is not None and (conflict is None or support[0] >= conflict[0]):
        fact = support[1]
        return _research_receipt(
            sentence,
            fact,
            Verdict.SUPPORTED,
            f"verbatim research quote {fact.fact_id}",
        )
    if conflict is not None:
        fact = conflict[1]
        return _research_receipt(
            sentence,
            fact,
            Verdict.CONTRADICTED,
            f"number or date conflicts with research fact {fact.fact_id}",
        )
    return None


def _fact_usable(fact: ResearchFact) -> bool:
    if fact.injection_flagged or not fact.entity or not fact.quote:
        return False
    return _SHA256_RE.fullmatch(fact.source_sha256) is not None


def _research_conflict(sentence: Sentence, fact: ResearchFact, recall_words: float) -> bool:
    if recall_words < RESEARCH_RECALL_MIN:
        return False
    numeric = [token for token in sentence.risk_tokens if token.kind in NUMERIC_KINDS]
    if not numeric or not any(char.isdigit() for char in fact.quote):
        return False
    return any(not _verbatim(token, fact.quote) for token in numeric)


def _verbatim(token: RiskToken, quote: str) -> bool:
    if token.kind == "entity":
        return token.surface in quote
    if token.kind == "absolute":
        return re.search(rf"(?<!\w){re.escape(token.surface)}(?!\w)", quote) is not None
    return bounded_surface(token.surface, quote)


def _approved_receipt(
    sentence: Sentence, claim: ApprovedClaim, verdict: Verdict, reason: str
) -> Receipt:
    return Receipt(
        claim_text=sentence.text,
        verdict=verdict,
        reason=reason,
        source_type=SourceType.APPROVED_CLAIM,
        source_id=claim.id,
        url=claim.source_url,
        quote=claim.text,
        quote_char_span=(0, len(claim.text)),
        source_sha256=sha256_text(claim.text),
    )


def _research_receipt(
    sentence: Sentence, fact: ResearchFact, verdict: Verdict, reason: str
) -> Receipt:
    return Receipt(
        claim_text=sentence.text,
        verdict=verdict,
        reason=reason,
        source_type=SourceType.RESEARCH,
        source_id=fact.fact_id,
        url=fact.source_url,
        quote=fact.quote,
        quote_char_span=fact.quote_char_span,
        source_sha256=fact.source_sha256,
    )


def _content_tokens(text: str, *, drop_numeric: bool) -> set[str]:
    lowered = text.lower().replace("us$", " usd ")
    lowered = lowered.replace("€", " eur ").replace("£", " gbp ").replace("$", " usd ")
    lowered = lowered.replace("%", " percent ")
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    tokens: set[str] = set()
    for token in lowered.split():
        if token in _STOP:
            continue
        if drop_numeric and re.fullmatch(r"\d+(?:\.\d+)?", token):
            continue
        tokens.add(token)
    return tokens


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _recall(part: set[str], whole: set[str]) -> float:
    if not part:
        return 0.0
    return len(part & whole) / len(part)
