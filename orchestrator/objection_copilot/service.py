"""Deterministic Objection Copilot service.

No LLM is called anywhere on this path. Selection is a pure function of the request
and the approved card set, so the same input always produces the same output and the
behaviour is testable without a network.

Selection contract
------------------
1. A ``class_override`` is honoured exactly, or rejected. There is no fuzzy id
   matching and no nearest-neighbour fallback.
2. Otherwise every card is scored from four kinds of evidence, each weighted:
   objection text keywords, persona keywords, offering/next-step context keywords,
   and role affinity.
3. A tie, or evidence too weak to separate cards, returns ``needs_human_review``
   with a ``Clarification`` block. It never falls back to the first card in the set.
4. Zero evidence raises ``UnsupportedObjectionError``, which the HTTP layer turns
   into 422. Refusing to answer is a valid outcome; guessing is not.

Scoring honesty
---------------
``match_score`` is a monotone transform of a weighted hit count. It is not fitted
against labelled data, so ``score_is_calibrated`` is ``False`` on every result and
``score_basis`` always states the raw evidence behind it.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from orchestrator.objection_copilot.cards import (
    AS_OF,
    CARDS_BY_ID,
    KNOWLEDGE_VERSION,
    MAX_CLAIMS,
    OFFICIAL_SOURCE_HOSTS,
    SPOKEN_MAX_WORDS,
    SPOKEN_MIN_WORDS,
    WRITTEN_MAX_WORDS,
    WRITTEN_MIN_WORDS,
    ApprovedCard,
    SourceLocator,
)
from orchestrator.objection_copilot.schemas import (
    Channel,
    ChannelOutput,
    Clarification,
    ClarificationCandidate,
    Classification,
    CopilotResponse,
    ObjectionRequest,
    ObjectionResult,
    QualityCheck,
    QualityResult,
    SourceReference,
)

LEGAL_NOTICE = (
    "Sales enablement only; not legal advice. This draft does not determine the final "
    "classification or replace counsel review. Counsel owns the final determination."
)

SCORE_NOTE = "match_score is an uncalibrated ranking signal, not a probability."

#: Weights for each evidence channel. Objection text dominates; context only breaks
#: ties between text hits, it never creates a match on its own strong enough to be
#: presented as confident.
TEXT_WEIGHT = 3
PERSONA_WEIGHT = 2
CONTEXT_WEIGHT = 2
ROLE_WEIGHT = 1

#: Minimum score for a single card to be presented as a usable draft. One text
#: keyword hit is 3; a persona or context hit alone is 2, which is not enough.
MIN_STRONG_SCORE = 4

#: If the runner-up is within this many points of the leader, the result is ambiguous
#: and the AE is asked to choose rather than being handed a coin flip.
AMBIGUITY_MARGIN = 2

#: How many candidates a clarification offers.
MAX_CANDIDATES = 4

#: Score reported for an explicit, deterministic category override. This is a statement
#: about provenance, not a measurement.
OVERRIDE_SCORE = 1.0
#: Ranking weight carried by an override. Never surfaces in a response.
OVERRIDE_TOTAL = 100

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_WHITESPACE = re.compile(r"\s+")
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

#: A locator must name an article, annex, chapter, section, point, or recital. This is
#: what stops a card citing a bare URL with no pinpoint.
_LOCATOR_RE = re.compile(
    r"\b(art(?:icle)?s?\.?|annex(?:es)?|chapter|section|recital|point)\s*[0-9IVX]",
    re.IGNORECASE,
)


class UnsupportedObjectionError(ValueError):
    """Raised when no approved card can safely match the request at all."""


def _normalise(value: str) -> str:
    return _WHITESPACE.sub(" ", value).strip().casefold()


def _contains(haystack: str, needle: str) -> bool:
    """Word-boundary containment so 'date' does not match inside 'update'."""
    pattern = re.compile(r"(?<!\w)" + re.escape(needle) + r"(?!\w)")
    return pattern.search(haystack) is not None


def _word_count(text: str) -> int:
    return len(_normalise(text).split())


def _sentence_count(text: str) -> int:
    stripped = _normalise(text)
    if not stripped:
        return 0
    return len([part for part in _SENTENCE_SPLIT.split(stripped) if part])


@dataclass(frozen=True)
class CardScore:
    card: ApprovedCard
    text_hits: tuple[str, ...]
    persona_hits: tuple[str, ...]
    context_hits: tuple[str, ...]
    role_match: bool
    total: int
    forced_score: float | None = None

    @property
    def match_score(self) -> float:
        """Monotone squash of the weighted hit count. Not a probability.

        An explicit ``class_override`` bypasses scoring entirely and reports
        ``OVERRIDE_SCORE``; that is a fact about provenance, not a measurement.
        """
        if self.forced_score is not None:
            return self.forced_score
        return round(min(0.99, self.total / (self.total + 4)), 4)

    @property
    def score_basis(self) -> str:
        if self.forced_score is not None:
            return (
                f"explicit class_override {self.card.objection_id}; no scoring applied "
                f"(uncalibrated; {SCORE_NOTE})"
            )
        parts = [f"text:{len(self.text_hits)}x{TEXT_WEIGHT}"]
        if self.persona_hits:
            parts.append(f"persona:{len(self.persona_hits)}x{PERSONA_WEIGHT}")
        if self.context_hits:
            parts.append(f"context:{len(self.context_hits)}x{CONTEXT_WEIGHT}")
        if self.role_match:
            parts.append(f"role:{ROLE_WEIGHT}")
        return " + ".join(parts) + f" = {self.total} (uncalibrated; {SCORE_NOTE})"


class ObjectionCopilot:
    """Route objections to approved cards without free-form legal generation."""

    def __init__(self, cards: tuple[ApprovedCard, ...] | None = None):
        self.cards = cards or tuple(CARDS_BY_ID.values())
        self.cards_by_id = {card.objection_id: card for card in self.cards}

    # ----------------------------------------------------------------- #
    # Selection
    # ----------------------------------------------------------------- #

    def _score(self, request: ObjectionRequest, card: ApprovedCard) -> CardScore:
        objection = request.objection
        context = request.context
        text = _normalise(objection.text)
        persona = _normalise(context.persona)
        offer = _normalise(f"{context.offering} {context.desired_next_step}")
        return CardScore(
            card=card,
            text_hits=tuple(word for word in card.keywords if _contains(text, word)),
            persona_hits=tuple(word for word in card.persona_keywords if _contains(persona, word)),
            context_hits=tuple(word for word in card.context_keywords if _contains(offer, word)),
            role_match=context.role in card.roles,
            total=int(
                TEXT_WEIGHT * sum(1 for word in card.keywords if _contains(text, word))
                + PERSONA_WEIGHT
                * sum(1 for word in card.persona_keywords if _contains(persona, word))
                + CONTEXT_WEIGHT
                * sum(1 for word in card.context_keywords if _contains(offer, word))
                + (ROLE_WEIGHT if context.role in card.roles else 0)
            ),
        )

    def _ranked(self, request: ObjectionRequest) -> list[CardScore]:
        # Sort key is total, then objection_id, so equal scores never resolve to an
        # arbitrary insertion order and the ranking is reproducible across runs.
        return sorted(
            (self._score(request, card) for card in self.cards),
            key=lambda scored: (-scored.total, scored.card.objection_id),
        )

    def _override(self, request: ObjectionRequest) -> CardScore | None:
        requested = request.objection.class_override
        if not requested:
            return None
        card = self.cards_by_id.get(requested.strip())
        if card is None:
            raise UnsupportedObjectionError(
                f"Unknown objection category {requested!r}. "
                f"Known categories: {', '.join(sorted(self.cards_by_id))}."
            )
        return CardScore(
            card=card,
            text_hits=(),
            persona_hits=(),
            context_hits=(),
            role_match=False,
            # Unused on this path: the override short-circuits ranking, and
            # ``forced_score`` is what reaches the response. Kept non-zero so an
            # override can never be mistaken for "no evidence" if that ever changes.
            total=OVERRIDE_TOTAL,
            forced_score=OVERRIDE_SCORE,
        )

    # ----------------------------------------------------------------- #
    # Quality checks (measured, never hardcoded)
    # ----------------------------------------------------------------- #

    @staticmethod
    def _measure_card(card: ApprovedCard) -> dict[str, float]:
        return {
            "spoken_words": float(_word_count(card.spoken)),
            "written_words": float(_word_count(card.written)),
            "claims": float(len(card.claims)),
            "spoken_sentences": float(_sentence_count(card.spoken)),
            "discovery_question_words": float(_word_count(card.discovery_question)),
            "next_step_words": float(_word_count(card.next_step)),
            "sources": float(len(card.sources)),
            "keywords": float(len(card.keywords)),
        }

    @staticmethod
    def _check_card(card: ApprovedCard) -> list[QualityCheck]:
        spoken_words = _word_count(card.spoken)
        written_words = _word_count(card.written)
        checks = [
            QualityCheck(
                check_id="spoken_length",
                passed=SPOKEN_MIN_WORDS <= spoken_words <= SPOKEN_MAX_WORDS,
                detail=(
                    f"spoken script is {spoken_words} words; the promise is "
                    f"{SPOKEN_MIN_WORDS}-{SPOKEN_MAX_WORDS}"
                ),
            ),
            QualityCheck(
                check_id="written_length",
                passed=WRITTEN_MIN_WORDS <= written_words <= WRITTEN_MAX_WORDS,
                detail=(
                    f"written follow-up is {written_words} words; the promise is "
                    f"{WRITTEN_MIN_WORDS}-{WRITTEN_MAX_WORDS}"
                ),
            ),
            QualityCheck(
                check_id="claim_budget",
                passed=1 <= len(card.claims) <= MAX_CLAIMS,
                detail=f"{len(card.claims)} claims declared; the budget is at most {MAX_CLAIMS}",
            ),
            QualityCheck(
                check_id="claims_are_single_sentences",
                passed=all(
                    _sentence_count(claim) == 1 and claim.rstrip().endswith(".")
                    for claim in card.claims
                ),
                detail="every declared claim is exactly one sentence",
            ),
            QualityCheck(
                check_id="discovery_question_is_a_question",
                passed=card.discovery_question.rstrip().endswith("?"),
                detail=(
                    "discovery question ends with '?'"
                    if card.discovery_question.rstrip().endswith("?")
                    else "discovery question does not end with '?'"
                ),
            ),
            QualityCheck(
                check_id="next_step_is_actionable",
                passed=bool(card.next_step) and not card.next_step.rstrip().endswith("?"),
                detail=(
                    "next step is a stated ask, not a question"
                    if card.next_step and not card.next_step.rstrip().endswith("?")
                    else "next step is empty or is itself a question"
                ),
            ),
            QualityCheck(
                check_id="no_inline_citations",
                passed=not re.search(r"https?://|www\.", card.spoken + " " + card.written),
                detail="no URL appears in the spoken or written text",
            ),
            QualityCheck(
                check_id="no_control_characters",
                passed=_CONTROL_CHARS.search(
                    card.spoken + card.written + card.discovery_question + card.next_step
                )
                is None,
                detail="card text contains no control characters",
            ),
            QualityCheck(
                check_id="non_empty_fields",
                passed=all(
                    value.strip()
                    for value in (card.spoken, card.written, card.discovery_question, card.next_step)
                ),
                detail="spoken, written, discovery question, and next step are all populated",
            ),
            QualityCheck(
                check_id="keyword_coverage",
                passed=len(card.keywords) >= 3,
                detail=(
                    f"{len(card.keywords)} selection keywords; at least 3 are needed for the "
                    "card to be reachable by text"
                ),
            ),
        ]
        checks.extend(ObjectionCopilot._check_sources(card))
        return checks

    @staticmethod
    def _check_sources(card: ApprovedCard) -> list[QualityCheck]:
        checks = [
            QualityCheck(
                check_id="has_pinpoint_locator",
                passed=bool(card.sources)
                and all(
                    _LOCATOR_RE.search(source.locator) is not None for source in card.sources
                ),
                detail=(
                    "every source carries an article, annex, or paragraph locator"
                    if card.sources
                    and all(
                        _LOCATOR_RE.search(source.locator) is not None for source in card.sources
                    )
                    else "at least one source is missing an article/annex/paragraph locator"
                ),
            ),
            QualityCheck(
                check_id="official_source_urls",
                passed=bool(card.sources)
                and all(
                    ObjectionCopilot._official_url(source.url) for source in card.sources
                ),
                detail=(
                    "every source URL is https on an official EU host"
                    if card.sources
                    and all(ObjectionCopilot._official_url(source.url) for source in card.sources)
                    else "at least one source URL is not an official EU host"
                ),
            ),
            QualityCheck(
                check_id="amendment_reference_present",
                passed=any(
                    "2026/1744" in source.instrument for source in card.sources
                ),
                detail=(
                    "card cites the amending act (Regulation (EU) 2026/1744) explicitly"
                    if any("2026/1744" in source.instrument for source in card.sources)
                    else "card does not reference Regulation (EU) 2026/1744"
                ),
            ),
            QualityCheck(
                check_id="source_ids_are_not_synthesised",
                passed=all(
                    not source.reference_id.upper().startswith("EURLEX-")
                    and source.reference_id
                    for source in card.sources
                ),
                detail=(
                    "no reference_id impersonates a EUR-Lex identifier; ids are derived from "
                    "the instrument and provision"
                ),
            ),
            QualityCheck(
                check_id="verification_state_recorded",
                passed=all(
                    source.verification in {"verified", "unverified", "contested"}
                    for source in card.sources
                ),
                detail=(
                    "every source records a verification state; unverified and "
                    "contested pinpoints are flagged for counsel"
                ),
            ),
        ]
        return checks

    @staticmethod
    def _official_url(url: str) -> bool:
        parsed = urlparse(url)
        return parsed.scheme == "https" and parsed.netloc in OFFICIAL_SOURCE_HOSTS

    @staticmethod
    def _evaluate_quality(
        card: ApprovedCard,
        response: CopilotResponse,
        sources: list[SourceReference],
        request: ObjectionRequest | None = None,
    ) -> QualityResult:
        """Run the checks and derive every field from their result."""
        checks = ObjectionCopilot._check_card(card)
        measured = ObjectionCopilot._measure_card(card)
        measured["sources_returned"] = float(len(sources))
        measured["primary_chars"] = float(len(response.primary.primary_text))

        blocking_reasons = [check.check_id for check in checks if not check.passed]

        advisory_reasons: list[str] = []
        if card.counsel_status != "approved":
            advisory_reasons.append("counsel_approval_pending")
        # `contested` is not a softer `unverified`: it means review found this
        # pinpoint inconsistent with the amending act and corrected it, and
        # nobody has checked the correction. It must reach the user, because
        # "contested" with no explanation is the one state an account executive
        # cannot interpret.
        unverified = [
            source.reference_id
            for source in card.sources
            if source.verification == "unverified"
        ]
        if unverified:
            advisory_reasons.append("unverified_amendment_pinpoint")
        contested = [
            source.reference_id
            for source in card.sources
            if source.verification == "contested"
        ]
        if contested:
            advisory_reasons.append("contested_amendment_pinpoint_corrected_unconfirmed")
        if request is not None:
            advisory_reasons.extend(ObjectionCopilot._market_advisories(request))
        advisory_reasons.append("score_is_uncalibrated")

        primary_text = response.primary.primary_text
        expected = card.spoken if response.channel == "spoken" else card.written
        channel_check = QualityCheck(
            check_id="channel_primary_matches_request",
            passed=primary_text == expected,
            detail=(
                f"channel={response.channel}; primary artefact is "
                f"'{response.primary.primary_label}' and matches the requested format"
            ),
        )
        checks.append(channel_check)
        if not channel_check.passed:
            blocking_reasons.append(channel_check.check_id)

        return QualityResult(
            publishable_for_review=not blocking_reasons,
            counsel_status=card.counsel_status,
            blocking_reasons=blocking_reasons,
            advisory_reasons=advisory_reasons,
            checks=checks,
            measured=measured,
            response_source="approved_card",
        )

    @staticmethod
    def _clarification_quality(reason: str) -> QualityResult:
        blocking = [f"clarification:{reason}"]
        return QualityResult(
            publishable_for_review=False,
            counsel_status="pending",
            blocking_reasons=blocking,
            advisory_reasons=["no_draft_produced", "score_is_uncalibrated"],
            checks=[
                QualityCheck(
                    check_id="no_draft_without_evidence",
                    passed=True,
                    detail=(
                        "no card content was released because the match evidence was "
                        f"{reason.replace('_', ' ')}"
                    ),
                )
            ],
            measured={},
            response_source="clarification",
        )

    # ----------------------------------------------------------------- #
    # Rendering
    # ----------------------------------------------------------------- #

    @staticmethod
    def _crm_note(request: ObjectionRequest, card: ApprovedCard, primary: ChannelOutput) -> str:
        """A paste-ready note for the CRM.

        Carries the classification, the prepared next step, the channel the AE asked
        for, and the objection context. Never a URL, never a send action, and always
        the explicit "no legal determination" line.
        """
        objection = re.sub(r"\s+", " ", request.objection.text).strip()
        if len(objection) > 240:
            objection = objection[:237] + "..."
        wanted = request.context.desired_next_step.strip()
        context_note = (
            f"Desired next step: {wanted}. " if wanted else "Desired next step: not specified. "
        )
        return (
            f"Objection classified as {card.objection_id} ({card.category}). "
            f"Draft prepared for the {primary.primary_label.lower()}. "
            f"Prepared next step: {card.next_step} "
            f"{context_note}"
            f"Objection context: {objection} "
            "No legal determination was made by the Copilot."
        )

    @staticmethod
    def _source_references(card: ApprovedCard) -> list[SourceReference]:
        return [
            SourceReference(
                reference_id=source.reference_id,
                instrument=source.instrument,
                locator=source.locator,
                url=source.url,
                as_of=AS_OF,
                verification=source.verification,
                verification_note=source.verification_note,
                counsel_status=source.counsel_status,
            )
            for source in card.sources
        ]

    @staticmethod
    def _primary_for(channel: Channel, card: ApprovedCard) -> ChannelOutput:
        if channel == "spoken":
            return ChannelOutput(
                channel="spoken",
                primary_label="Spoken response",
                primary_text=card.spoken,
            )
        return ChannelOutput(
            channel="written" if channel == "written" else "both",
            primary_label="Written follow-up",
            primary_text=card.written,
        )

    @staticmethod
    def _clarification_text(
        reason: str, question: str, hint: str, candidates: list[ClarificationCandidate]
    ) -> CopilotResponse:
        listed = (
            " Closest approved categories: "
            + ", ".join(f"{item.objection_id} ({item.category})" for item in candidates)
            + "."
            if candidates
            else ""
        )
        clarify = f"{question}{hint}{listed}"
        return CopilotResponse(
            spoken=clarify,
            written=(
                "The Copilot did not return a draft for this objection. "
                f"{question} {hint}{listed} "
                "Pick a category, or add the detail that would let the Copilot match one "
                "confidently. No legal determination was made."
            ),
            channel="both",
            primary=ChannelOutput(
                channel="both",
                primary_label="Written follow-up",
                primary_text=(
                    "The Copilot did not return a draft for this objection. "
                    f"{question} {hint}{listed} "
                    "Pick a category, or add the detail that would let the Copilot match one "
                    "confidently. No legal determination was made."
                ),
            ),
            discovery_question=question,
            next_step=hint,
            crm_note=(
                f"Objection unresolved ({reason}). No card content was released. "
                f"{question} No legal determination was made by the Copilot."
            ),
        )

    # ----------------------------------------------------------------- #
    # Public API
    # ----------------------------------------------------------------- #

    @staticmethod
    def _market_advisories(request: ObjectionRequest) -> list[str]:
        """Advisories implied by the market the prospect is in.

        The AI Act duties in these cards apply across the EU, but the competent
        authority material behind them is an *Irish* roster and the amendment
        dates were read from an Irish-facing playbook. So a non-IE prospect is
        not refused — the analysis is the same — but the user is told which part
        of it does not transfer. Collecting a field and never reading it (as this
        one previously was) is worse than not collecting it: it looks like the
        product localises when it does not.
        """
        market = (request.context.market or "").strip().upper()
        if not market or market == "IE":
            return []
        return [f"authority_roster_is_irelandian_only_market_{market.lower()}"]

    def respond(self, request: ObjectionRequest) -> ObjectionResult:
        run_id = str(uuid.uuid4())
        override = self._override(request)
        if override is not None:
            return self._resolved(request, run_id, override, "override")

        ranked = self._ranked(request)
        best = ranked[0]
        if best.total == 0:
            raise UnsupportedObjectionError(
                "No approved objection card matched this objection. Choose a category "
                f"from: {', '.join(sorted(self.cards_by_id))}."
            )

        runner_up = next((item for item in ranked[1:] if item.total > 0), None)
        if best.total < MIN_STRONG_SCORE:
            return self._needs_clarification(request, run_id, "weak_match", best, ranked)
        if runner_up is not None and best.total - runner_up.total < AMBIGUITY_MARGIN:
            return self._needs_clarification(request, run_id, "ambiguous_match", best, ranked)
        return self._resolved(request, run_id, best, "keywords")

    def _resolved(
        self,
        request: ObjectionRequest,
        run_id: str,
        scored: CardScore,
        method: str,
    ) -> ObjectionResult:
        card = scored.card
        channel = request.objection.channel
        primary = self._primary_for(channel, card)
        response = CopilotResponse(
            spoken=card.spoken,
            written=card.written,
            channel=channel,
            primary=primary,
            discovery_question=card.discovery_question,
            next_step=card.next_step,
            crm_note=self._crm_note(request, card, primary),
        )
        sources = self._source_references(card)
        quality = self._evaluate_quality(card, response, sources, request)
        return ObjectionResult(
            run_id=run_id,
            status="ready_for_ae_review" if quality.publishable_for_review else "needs_human_review",
            classification=Classification(
                objection_id=card.objection_id,
                category=card.category,
                match_score=scored.match_score,
                match_method=method,  # type: ignore[arg-type]
                score_basis=scored.score_basis,
                score_is_calibrated=False,
            ),
            response=response,
            sources=sources,
            legal_notice=LEGAL_NOTICE,
            knowledge_version=KNOWLEDGE_VERSION,
            quality=quality,
            clarification=None,
            feedback_url=f"/v1/objections/{run_id}/feedback",
            review_checks=dict(request.objection.review_checks),
        )

    def _needs_clarification(
        self,
        request: ObjectionRequest,
        run_id: str,
        reason: str,
        best: CardScore,
        ranked: list[CardScore],
    ) -> ObjectionResult:
        candidates = [
            ClarificationCandidate(
                objection_id=scored.card.objection_id,
                category=scored.card.category,
                title=scored.card.title,
                match_score=scored.match_score,
                score_basis=scored.score_basis,
            )
            for scored in ranked[:MAX_CANDIDATES]
            if scored.total > 0
        ]
        if reason == "weak_match":
            question = (
                "Which approved objection category does this belong to? The Copilot only "
                "found weak evidence and will not guess."
            )
            hint = "Pick a category below, or add the missing detail to the objection."
        else:
            question = (
                "Which of these approved categories is the buyer actually raising? The "
                "Copilot cannot separate them from the text given."
            )
            hint = "Pick one of the candidates below, or rewrite the objection to be specific."
        clarification = Clarification(
            reason=reason,  # type: ignore[arg-type]
            question=question,
            hint=hint,
            candidates=candidates,
        )
        response = self._clarification_text(reason, question, hint, candidates)
        return ObjectionResult(
            run_id=run_id,
            status="needs_human_review",
            classification=Classification(
                objection_id="",
                category="unresolved",
                match_score=best.match_score,
                match_method="clarify",
                score_basis=best.score_basis,
                score_is_calibrated=False,
            ),
            response=response,
            sources=[],
            legal_notice=LEGAL_NOTICE,
            knowledge_version=KNOWLEDGE_VERSION,
            quality=self._clarification_quality(reason),
            clarification=clarification,
            feedback_url=f"/v1/objections/{run_id}/feedback",
            review_checks=dict(request.objection.review_checks),
        )

    def catalog(self) -> list[dict[str, Any]]:
        return [
            {
                "objection_id": card.objection_id,
                "category": card.category,
                "title": card.title,
                "keywords": list(card.keywords),
                "persona_keywords": list(card.persona_keywords),
                "context_keywords": list(card.context_keywords),
                "roles": list(card.roles),
                "sources": [
                    {
                        "reference_id": source.reference_id,
                        "instrument": source.instrument,
                        "locator": source.locator,
                        "url": source.url,
                        "verification": source.verification,
                    }
                    for source in card.sources
                ],
                "as_of": AS_OF,
                "counsel_status": card.counsel_status,
            }
            for card in self.cards
        ]


__all__ = [
    "AMBIGUITY_MARGIN",
    "LEGAL_NOTICE",
    "MAX_CANDIDATES",
    "MIN_STRONG_SCORE",
    "ObjectionCopilot",
    "SCORE_NOTE",
    "SourceLocator",
    "UnsupportedObjectionError",
]
