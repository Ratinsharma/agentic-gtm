"""Tests for approved-card Objection Copilot behavior."""
import pytest

from orchestrator.evals.taxonomy import STABLE_OBJECTION_IDS
from orchestrator.objection_copilot import (
    ObjectionCopilot,
    ObjectionRequest,
    UnsupportedObjectionError,
)


def test_taxonomy_has_fifteen_stable_objections():
    assert len(STABLE_OBJECTION_IDS) == 15
    assert len(set(STABLE_OBJECTION_IDS)) == 15


def test_cards_cover_taxonomy_and_expose_pending_counsel_status():
    cards = ObjectionCopilot().catalog()
    assert len(cards) == 15
    assert all(card["counsel_status"] == "pending" for card in cards)
    assert all(card["source"].startswith("https://eur-lex.europa.eu/") for card in cards)


def test_high_risk_objection_routes_to_card():
    request = ObjectionRequest.model_validate(
        {"objection": {"text": "How do we know this is not high-risk?"}}
    )
    result = ObjectionCopilot().respond(request)
    assert result.classification.objection_id == "2.1"
    assert result.status == "ready_for_ae_review"
    assert "not legal advice" in result.legal_notice.lower()
    assert result.quality.response_source == "approved_card"
    assert result.response.spoken
    assert result.response.next_step


def test_explicit_category_is_honored():
    request = ObjectionRequest.model_validate(
        {"objection": {"text": "Tell me about penalties", "objection_id": "3.1"}}
    )
    result = ObjectionCopilot().respond(request)
    assert result.classification.objection_id == "3.1"
    assert result.classification.match_method == "requested"


def test_unknown_or_unmatched_request_requires_clarification():
    with pytest.raises(UnsupportedObjectionError):
        ObjectionCopilot().respond(
            ObjectionRequest.model_validate({"objection": {"text": "What is your price?"}})
        )
    with pytest.raises(UnsupportedObjectionError):
        ObjectionCopilot().respond(
            ObjectionRequest.model_validate(
                {"objection": {"text": "Unknown category", "objection_id": "99.9"}}
            )
        )


def test_response_does_not_invent_citations_or_send_actions():
    request = ObjectionRequest.model_validate(
        {"objection": {"text": "Our DPO says legal has not approved this."}}
    )
    result = ObjectionCopilot().respond(request)
    assert len(result.sources) == 1
    assert result.sources[0].source_id == "EURLEX-1.2"
    assert "http" not in result.response.crm_note.lower()
    assert "send" not in result.response.crm_note.lower()
