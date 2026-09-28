"""Tests for the approved-card Objection Copilot behaviour.

Covers: taxonomy coverage, deterministic selection, the class override, the
clarify path, score honesty, measured quality, channel behaviour, and source shape.
"""
import pytest
from pydantic import ValidationError

from orchestrator.evals.taxonomy import STABLE_OBJECTION_IDS
from orchestrator.objection_copilot import (
    AI_ACT_URL,
    APPROVED_CARDS,
    AS_OF,
    KNOWLEDGE_VERSION,
    OMNIBUS_URL,
    ObjectionCopilot,
    ObjectionRequest,
    UnsupportedObjectionError,
)
from orchestrator.objection_copilot.cards import CARDS_BY_ID
from orchestrator.objection_copilot.service import (
    AMBIGUITY_MARGIN,
    MIN_STRONG_SCORE,
    SCORE_NOTE,
)


def _request(text: str, **objection: object) -> ObjectionRequest:
    return ObjectionRequest.model_validate({"objection": {"text": text, **objection}})


def _context(**context: object) -> ObjectionRequest:
    return ObjectionRequest.model_validate(
        {"objection": {"text": "Tell me about the obligations"}, "context": context}
    )


# --------------------------------------------------------------------------- #
# Card set
# --------------------------------------------------------------------------- #


def test_taxonomy_has_fifteen_stable_objections():
    assert len(STABLE_OBJECTION_IDS) == 15
    assert len(set(STABLE_OBJECTION_IDS)) == 15


def test_cards_cover_taxonomy_and_expose_pending_counsel_status():
    cards = ObjectionCopilot().catalog()
    assert len(cards) == 15
    assert all(card["counsel_status"] == "pending" for card in cards)
    assert {card["objection_id"] for card in cards} == set(STABLE_OBJECTION_IDS)


def test_every_card_source_points_at_an_official_eli_url():
    for card in APPROVED_CARDS:
        assert card.sources, card.objection_id
        for source in card.sources:
            assert source.url.startswith("https://eur-lex.europa.eu/eli/reg/")
            assert source.url in {AI_ACT_URL, OMNIBUS_URL}


def test_every_card_names_the_amending_act_explicitly():
    for card in APPROVED_CARDS:
        assert any("2026/1744" in source.instrument for source in card.sources), card.objection_id


def test_no_source_id_impersonates_a_eurlex_identifier():
    for card in APPROVED_CARDS:
        for source in card.sources:
            assert not source.reference_id.upper().startswith("EURLEX-")
            assert source.reference_id


def test_unverified_amendment_pinpoints_are_labelled_not_hidden():
    unverified = [
        source
        for card in APPROVED_CARDS
        for source in card.sources
        if source.verification == "unverified"
    ]
    assert unverified, "expected at least one amendment pinpoint to be unverified"
    for source in unverified:
        assert "counsel must confirm" in source.verification_note.lower()


# --------------------------------------------------------------------------- #
# Deterministic selection
# --------------------------------------------------------------------------- #


def test_high_risk_objection_routes_to_card():
    result = ObjectionCopilot().respond(_request("How do we know this is not high-risk?"))
    assert result.classification.objection_id == "2.1"
    assert result.status == "ready_for_ae_review"
    assert "not legal advice" in result.legal_notice.lower()
    assert result.quality.response_source == "approved_card"
    assert result.response.spoken
    assert result.response.next_step


def test_selection_is_deterministic_across_repeated_calls():
    copilot = ObjectionCopilot()
    request = _request("We need to wait until the AI Act is fully enforceable")
    first = copilot.respond(request)
    for _ in range(5):
        again = copilot.respond(request)
        assert again.classification.objection_id == first.classification.objection_id
        assert again.classification.match_score == first.classification.match_score
        assert again.classification.score_basis == first.classification.score_basis


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("We need to wait until the EU AI Act is fully enforceable", "1.1"),
        ("Our legal team said to hold off until there is more guidance", "1.2"),
        ("What if our use case is reclassified as high-risk later", "2.2"),
        ("What are the penalties and can we be fined 7% of turnover", "3.1"),
        ("We need Article 15 cybersecurity documentation", "4.1"),
        ("How does the system handle Article 14 human oversight", "4.2"),
        ("A competitor also says their product is compliant", "5.1"),
        ("We are already struggling with GDPR and this is too much", "6.1"),
        ("Article 4 AI literacy means our people are not ready", "7.1"),
        ("What must we do as a deployer once we go live", "7.2"),
        ("Do we have to complete a fundamental rights impact assessment", "7.3"),
        ("Can we reconfigure the system and become the provider", "8.1"),
        ("Customers will need to know they are talking to a bot", "9.1"),
        ("Your product uses a GPAI foundation model, what changes for us", "10.1"),
    ],
)
def test_each_category_is_reachable_from_realistic_phrasing(text, expected):
    result = ObjectionCopilot().respond(_request(text))
    assert result.classification.objection_id == expected
    assert result.status == "ready_for_ae_review"


# --------------------------------------------------------------------------- #
# Context awareness
# --------------------------------------------------------------------------- #


def test_role_context_changes_the_ranking_deterministically():
    deployer = ObjectionCopilot().respond(
        ObjectionRequest.model_validate(
            {
                "objection": {"text": "What must we do as a deployer once we go live"},
                "context": {"role": "deployer", "persona": "DPO"},
            }
        )
    )
    assert deployer.classification.objection_id == "7.2"
    assert "persona" in deployer.classification.score_basis
    assert "role" in deployer.classification.score_basis


def test_offering_and_desired_next_step_feed_the_score():
    result = ObjectionCopilot().respond(
        ObjectionRequest.model_validate(
            {
                "objection": {"text": "Is this something we can deploy next quarter"},
                "context": {
                    "offering": "AI recruitment screening assistant",
                    "desired_next_step": "annex iii classification session",
                },
            }
        )
    )
    assert "context:" in result.classification.score_basis
    assert result.classification.objection_id == "2.1"


def test_persona_alone_is_never_enough_to_produce_a_draft():
    result = ObjectionCopilot().respond(
        _context(role="deployer", persona="DPO", offering="", desired_next_step="")
    )
    assert result.status == "needs_human_review"
    assert result.classification.match_method == "clarify"
    assert result.quality.publishable_for_review is False


# --------------------------------------------------------------------------- #
# Class override
# --------------------------------------------------------------------------- #


def test_explicit_category_override_is_honoured_exactly():
    result = ObjectionCopilot().respond(
        _request("Tell me about penalties", class_override="3.1")
    )
    assert result.classification.objection_id == "3.1"
    assert result.classification.match_method == "override"
    assert result.classification.match_score == 1.0
    assert "class_override" in result.classification.score_basis


def test_class_override_is_deterministic_even_against_conflicting_text():
    result = ObjectionCopilot().respond(
        _request("How do we know this is not high-risk?", class_override="7.3")
    )
    assert result.classification.objection_id == "7.3"
    assert result.classification.match_method == "override"


def test_unknown_class_override_is_rejected_not_approximated():
    with pytest.raises(UnsupportedObjectionError) as excinfo:
        ObjectionCopilot().respond(_request("anything", class_override="99.9"))
    assert "99.9" in str(excinfo.value)
    assert "Known categories" in str(excinfo.value)


# --------------------------------------------------------------------------- #
# Clarify / refuse rather than guess
# --------------------------------------------------------------------------- #


def test_no_evidence_is_refused_rather_than_first_matched():
    with pytest.raises(UnsupportedObjectionError) as excinfo:
        ObjectionCopilot().respond(_request("What is your price?"))
    assert "No approved objection card matched" in str(excinfo.value)


def test_weak_single_keyword_match_returns_clarify_not_a_guess():
    result = ObjectionCopilot().respond(_request("Tell me about security"))
    assert result.status == "needs_human_review"
    assert result.classification.match_method == "clarify"
    assert result.classification.objection_id == ""
    assert result.clarification is not None
    assert result.clarification.reason == "weak_match"
    assert result.clarification.candidates
    assert result.sources == []
    assert result.quality.publishable_for_review is False


def test_review_checks_are_recorded_and_the_vocabulary_is_closed():
    """A checklist nothing stores is four clicks that teach nobody anything.

    The keys are closed so the field cannot become a free-form box for whatever
    an account executive feels like typing into it.
    """
    from orchestrator.objection_copilot.schemas import REVIEW_CHECKS

    assert set(REVIEW_CHECKS) == {
        "de-identified",
        "source-checked",
        "no-conclusion",
        "recipient-confirmed",
    }
    checked = ObjectionCopilot().respond(
        _request("Tell me about security", review_checks={"source-checked": True})
    )
    assert checked.review_checks == {"source-checked": True}

    with pytest.raises(ValidationError):
        _request("Tell me about security", review_checks={"looks-fine-to-me": True})


def test_a_contested_pinpoint_raises_an_advisory_and_says_what_it_means():
    """`contested` is not a softer `unverified`, so it must not read like one."""
    from orchestrator.objection_copilot.cards import APPROVED_CARDS

    contested = {
        card.objection_id
        for card in APPROVED_CARDS
        for source in card.sources
        if source.verification == "contested"
    }
    assert contested, "the corrected-but-unconfirmed pins must stay flagged"
    for objection_id in sorted(contested):
        result = ObjectionCopilot().respond(
            ObjectionRequest.model_validate(
                {
                    "objection": {"text": "test", "class_override": objection_id},
                }
            )
        )
        assert "contested_amendment_pinpoint_corrected_unconfirmed" in (
            result.quality.advisory_reasons
        ), objection_id


def test_a_non_irish_market_says_which_material_does_not_transfer():
    """The field was collected and never read, which is worse than not having it."""
    def resolved(market: str):
        return ObjectionCopilot().respond(
            ObjectionRequest.model_validate(
                {
                    "objection": {
                        "text": "What are the penalties for this",
                        "class_override": "3.1",
                    },
                    "context": {"market": market},
                }
            )
        )

    abroad = resolved("NL")
    assert abroad.status == "ready_for_ae_review"
    assert any(
        reason.startswith("authority_roster_is_irelandian_only_market_nl")
        for reason in abroad.quality.advisory_reasons
    )
    # An Irish prospect gets no such note: the roster is theirs.
    irish = resolved("IE")
    assert not any(
        "irelandian_only" in reason for reason in irish.quality.advisory_reasons
    )


def test_ambiguous_match_returns_clarify_with_candidates():
    # "lawyer dpo" are legal-sign-off signals (1.2) and "oversight escalation"
    # are human-oversight signals (4.2). Two keyword hits each, so the cards tie
    # above the strong-match threshold and the router must ask rather than pick
    # the lower id.
    request = ObjectionRequest.model_validate(
        {
            "objection": {"text": "lawyer dpo human oversight autonomy"},
            "context": {"role": "unknown", "persona": ""},
        }
    )
    result = ObjectionCopilot().respond(request)
    assert result.status == "needs_human_review"
    assert result.classification.match_method == "clarify"
    assert result.classification.objection_id == ""
    assert result.clarification is not None
    assert result.clarification.reason == "ambiguous_match"
    assert len(result.clarification.candidates) >= 2
    assert [item.objection_id for item in result.clarification.candidates][:2] == [
        "1.2",
        "4.2",
    ]
    assert result.sources == []


def test_clarify_response_never_releases_card_content():
    result = ObjectionCopilot().respond(_request("Tell me about security"))
    for card in APPROVED_CARDS:
        assert card.spoken not in result.response.spoken
        assert card.written not in result.response.written


def test_clarify_candidates_are_ordered_by_score_then_id():
    result = ObjectionCopilot().respond(_request("Tell me about security"))
    assert result.clarification is not None
    candidates = result.clarification.candidates
    keys = [(-item.match_score, item.objection_id) for item in candidates]
    assert keys == sorted(keys)


# --------------------------------------------------------------------------- #
# Score honesty
# --------------------------------------------------------------------------- #


def test_match_score_is_never_presented_as_a_calibrated_probability():
    for text in (
        "How do we know this is not high-risk?",
        "Tell me about security",
        "A competitor also says their product is compliant",
    ):
        result = ObjectionCopilot().respond(_request(text))
        assert result.classification.score_is_calibrated is False
        assert "not a probability" in result.classification.score_basis
        assert SCORE_NOTE in result.classification.score_basis
        assert "score_is_uncalibrated" in result.quality.advisory_reasons


def test_score_basis_reports_the_raw_weighted_evidence():
    result = ObjectionCopilot().respond(_request("How do we know this is not high-risk?"))
    assert result.classification.score_basis.startswith("text:")
    assert f"= {3 * 2}" in result.classification.score_basis


def test_response_schema_no_longer_exposes_a_confidence_field():
    result = ObjectionCopilot().respond(_request("How do we know this is not high-risk?"))
    payload = result.model_dump(mode="json")
    assert "confidence" not in payload["classification"]
    assert "match_score" in payload["classification"]
    assert payload["classification"]["score_is_calibrated"] is False


# --------------------------------------------------------------------------- #
# Quality: measured, not hardcoded
# --------------------------------------------------------------------------- #


def test_quality_is_computed_by_running_checks():
    result = ObjectionCopilot().respond(_request("How do we know this is not high-risk?"))
    quality = result.quality
    assert len(quality.checks) >= 10
    assert all(check.detail for check in quality.checks)
    assert {check.check_id for check in quality.checks} >= {
        "spoken_length",
        "written_length",
        "claim_budget",
        "has_pinpoint_locator",
        "official_source_urls",
        "amendment_reference_present",
        "source_ids_are_not_synthesised",
        "channel_primary_matches_request",
    }
    assert quality.measured["spoken_words"] == 37
    assert quality.measured["written_words"] == 190
    assert quality.measured["claims"] == 2


def test_quality_flags_a_broken_card_instead_of_trusting_it():
    from orchestrator.objection_copilot.cards import ApprovedCard

    broken = ApprovedCard(
        objection_id="2.1",
        category="Risk Classification",
        title="broken",
        spoken="Too short.",
        written="Also too short.",
        claims=("Only one claim.",),
        discovery_question="Not a question",
        next_step="",
        keywords=("high-risk",),
        persona_keywords=(),
        context_keywords=(),
        roles=("provider",),
        sources=(),
    )
    copilot = ObjectionCopilot(cards=(broken,))
    result = copilot.respond(
        _request("How do we know this is not high-risk?", class_override="2.1")
    )
    failed = {check.check_id for check in result.quality.checks if not check.passed}
    assert {
        "spoken_length",
        "written_length",
        "discovery_question_is_a_question",
        "next_step_is_actionable",
        "has_pinpoint_locator",
        "official_source_urls",
        "amendment_reference_present",
        "keyword_coverage",
    } <= failed
    assert result.quality.publishable_for_review is False
    assert result.status == "needs_human_review"
    assert result.quality.blocking_reasons == sorted(
        result.quality.blocking_reasons, key=result.quality.blocking_reasons.index
    )


def test_quality_blocks_a_card_citing_a_non_official_host():
    from orchestrator.objection_copilot.cards import ApprovedCard, SourceLocator

    card = CARDS_BY_ID["2.1"]
    tampered = ApprovedCard(
        objection_id=card.objection_id,
        category=card.category,
        title=card.title,
        spoken=card.spoken,
        written=card.written,
        claims=card.claims,
        discovery_question=card.discovery_question,
        next_step=card.next_step,
        keywords=card.keywords,
        persona_keywords=card.persona_keywords,
        context_keywords=card.context_keywords,
        roles=card.roles,
        sources=(
            SourceLocator(
                reference_id="BLOG-1",
                instrument=card.sources[0].instrument,
                locator=card.sources[0].locator,
                url="https://example.com/ai-act",
                verification="verified",
                verification_note="",
            ),
        ),
    )
    result = ObjectionCopilot(cards=(tampered,)).respond(
        _request("How do we know this is not high-risk?")
    )
    failed = {check.check_id for check in result.quality.checks if not check.passed}
    assert "official_source_urls" in failed
    assert result.status == "needs_human_review"


def test_counsel_status_is_pending_and_advised_on_every_path():
    result = ObjectionCopilot().respond(_request("How do we know this is not high-risk?"))
    assert result.quality.counsel_status == "pending"
    assert all(card.counsel_status == "pending" for card in APPROVED_CARDS)
    assert "counsel_approval_pending" in result.quality.advisory_reasons
    assert all(source.counsel_status == "pending" for source in result.sources)


# --------------------------------------------------------------------------- #
# Channel behaviour
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("channel", "expected_label", "expected_source"),
    [
        ("spoken", "Spoken response", "spoken"),
        ("written", "Written follow-up", "written"),
        ("both", "Written follow-up", "written"),
    ],
)
def test_channel_selects_the_primary_artefact(channel, expected_label, expected_source):
    result = ObjectionCopilot().respond(
        _request("How do we know this is not high-risk?", channel=channel)
    )
    assert result.response.channel == channel
    assert result.response.primary.channel == channel
    assert result.response.primary.primary_label == expected_label
    assert result.response.primary.primary_text == getattr(
        ObjectionCopilot().cards_by_id["2.1"], expected_source
    )
    check = next(
        c for c in result.quality.checks if c.check_id == "channel_primary_matches_request"
    )
    assert check.passed is True


def test_invalid_channel_is_rejected():
    with pytest.raises(ValueError):
        _request("How do we know this is not high-risk?", channel="voice")


# --------------------------------------------------------------------------- #
# Sources and CRM note
# --------------------------------------------------------------------------- #


def test_response_does_not_invent_citations_or_send_actions():
    result = ObjectionCopilot().respond(
        _request("Our DPO says legal has not approved this")
    )
    assert len(result.sources) == 2
    assert result.sources[0].reference_id == "EU-2024-1689-ART-4"
    assert result.sources[0].url == AI_ACT_URL
    assert result.sources[1].url == OMNIBUS_URL
    assert "http" not in result.response.crm_note.lower()
    assert "no legal determination" in result.response.crm_note.lower()
    for outbound in ("email sent", "has been sent", "message sent", "scheduled the email"):
        assert outbound not in result.response.crm_note.lower()
    assert "https" not in result.response.spoken
    assert "https" not in result.response.written


def test_every_result_carries_the_as_of_and_knowledge_version():
    result = ObjectionCopilot().respond(_request("How do we know this is not high-risk?"))
    assert result.knowledge_version == KNOWLEDGE_VERSION
    assert all(source.as_of == AS_OF for source in result.sources)


def test_match_thresholds_are_exported_for_documentation():
    assert MIN_STRONG_SCORE == 4
    assert AMBIGUITY_MARGIN == 2
