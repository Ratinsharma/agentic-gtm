"""Deterministic service for approved objection cards."""
from __future__ import annotations

import re
import uuid
from typing import Any, Literal

from orchestrator.objection_copilot.cards import (
    AS_OF,
    CARDS_BY_ID,
    KNOWLEDGE_VERSION,
    ApprovedCard,
)
from orchestrator.objection_copilot.schemas import (
    Classification,
    CopilotResponse,
    ObjectionRequest,
    ObjectionResult,
    QualityResult,
    SourceReference,
)

LEGAL_NOTICE = (
    "Sales enablement only; not legal advice. This draft does not determine "
    "the final classification or replace counsel review. Counsel owns the final determination."
)


class UnsupportedObjectionError(ValueError):
    """Raised when no approved card can safely match the request."""


class ObjectionCopilot:
    """Route objections to approved cards without free-form legal generation."""

    def __init__(self, cards: tuple[ApprovedCard, ...] | None = None):
        self.cards = cards or tuple(CARDS_BY_ID.values())
        self.cards_by_id = {card.objection_id: card for card in self.cards}

    def _classify(
        self, request: ObjectionRequest
    ) -> tuple[ApprovedCard, Literal["requested", "keywords", "clarify"], float]:
        requested_id = request.objection.objection_id
        if requested_id:
            card = self.cards_by_id.get(requested_id)
            if card is None:
                raise UnsupportedObjectionError("Unknown objection category")
            return card, "requested", 1.0

        text = request.objection.text.casefold()
        scores = {
            card.objection_id: sum(1 for keyword in card.keywords if keyword in text)
            for card in self.cards
        }
        best_id, best_score = max(scores.items(), key=lambda item: item[1])
        if best_score < 1:
            raise UnsupportedObjectionError(
                "No approved objection card matched. Add context or choose a category."
            )
        confidence = min(0.55 + best_score * 0.12, 0.95)
        return self.cards_by_id[best_id], "keywords", confidence

    @staticmethod
    def _crm_note(request: ObjectionRequest, card: ApprovedCard) -> str:
        objection = re.sub(r"\s+", " ", request.objection.text).strip()
        if len(objection) > 240:
            objection = objection[:237] + "..."
        return (
            f"Objection classified as {card.objection_id} ({card.category}). "
            f"Prepared next step: {card.next_step} "
            f"Objection context: {objection} "
            "No legal determination was made by the Copilot."
        )

    def respond(self, request: ObjectionRequest) -> ObjectionResult:
        card, match_method, confidence = self._classify(request)
        run_id = str(uuid.uuid4())
        source = SourceReference(
            source_id=f"EURLEX-{card.objection_id}",
            title=card.source_title,
            url=card.source,
            as_of=AS_OF,
            counsel_status=card.counsel_status,
        )
        response = CopilotResponse(
            spoken=card.spoken,
            written=card.written,
            discovery_question=card.discovery_question,
            next_step=card.next_step,
            crm_note=self._crm_note(request, card),
        )
        quality = QualityResult(
            publishable_for_review=True,
            counsel_status=card.counsel_status,
            blocking_reasons=[],
            response_source="approved_card",
        )
        return ObjectionResult(
            run_id=run_id,
            status="ready_for_ae_review",
            classification=Classification(
                objection_id=card.objection_id,
                category=card.category,
                confidence=confidence,
                match_method=match_method,
            ),
            response=response,
            sources=[source],
            legal_notice=LEGAL_NOTICE,
            knowledge_version=KNOWLEDGE_VERSION,
            quality=quality,
            feedback_url=f"/v1/objections/{run_id}/feedback",
        )

    def catalog(self) -> list[dict[str, Any]]:
        return [
            {
                "objection_id": card.objection_id,
                "category": card.category,
                "title": card.title,
                "keywords": list(card.keywords),
                "source": card.source,
                "as_of": AS_OF,
                "counsel_status": card.counsel_status,
            }
            for card in self.cards
        ]
