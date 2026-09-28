"""Content tests for the 15 approved objection cards.

These assertions are the contract for the card text itself, independent of routing:
every card must be speakable, pasteable, sourced, and honest about what has not been
verified. They are deliberately mechanical so a rewrite that breaks usability fails
here rather than in a call.
"""
import re

import pytest

from orchestrator.objection_copilot import AI_ACT_URL, APPROVED_CARDS, OMNIBUS_URL
from orchestrator.objection_copilot.cards import (
    CARD_CONTENT,
    CARD_CONTENT_REQUIRED_KEYS,
    CARDS_BY_ID,
    MAX_CLAIMS,
    SPOKEN_MAX_WORDS,
    SPOKEN_MIN_WORDS,
    WRITTEN_MAX_WORDS,
    WRITTEN_MIN_WORDS,
)

ALL_IDS = tuple(sorted(CARDS_BY_ID))
LOCATOR_RE = re.compile(
    r"\b(art(?:icle)?s?\.?|annex(?:es)?|chapter|section|recital|point)\s*[0-9IVX]",
    re.IGNORECASE,
)
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _sentences(text: str) -> list[str]:
    return [part for part in SENTENCE_RE.split(text.strip()) if part]


# --------------------------------------------------------------------------- #
# Shape
# --------------------------------------------------------------------------- #


def test_fifteen_cards_one_per_taxonomy_id():
    assert len(APPROVED_CARDS) == 15
    assert len(CARDS_BY_ID) == 15
    assert set(CARD_CONTENT) == set(CARDS_BY_ID)


@pytest.mark.parametrize("objection_id", ALL_IDS)
def test_every_card_declares_every_required_field(objection_id):
    content = CARD_CONTENT[objection_id]
    assert set(CARD_CONTENT_REQUIRED_KEYS) <= set(content)
    for field in ("spoken", "written", "discovery_question", "next_step", "claims", "sources"):
        value = content[field]
        assert value, f"{objection_id}.{field} is empty"
        if isinstance(value, tuple):
            assert all(str(item).strip() for item in value), f"{objection_id}.{field}"
    # Keyword vocabularies may be empty on a card, but a card with no selection
    # surface at all is unreachable, which the keyword test catches separately.
    for field in ("keywords", "persona_keywords", "context_keywords", "roles"):
        assert isinstance(content[field], tuple), f"{objection_id}.{field}"


# --------------------------------------------------------------------------- #
# Spoken
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_spoken_is_speakable_length(card):
    words = len(card.spoken.split())
    assert SPOKEN_MIN_WORDS <= words <= SPOKEN_MAX_WORDS, (
        f"{card.objection_id} spoken is {words} words"
    )


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_spoken_is_two_or_three_short_sentences(card):
    assert 2 <= len(_sentences(card.spoken)) <= 3, card.objection_id


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_spoken_makes_at_most_two_claims(card):
    assert 1 <= len(card.claims) <= MAX_CLAIMS, card.objection_id
    for claim in card.claims:
        assert len(_sentences(claim)) == 1, f"{card.objection_id}: {claim}"
        assert claim.rstrip().endswith("."), f"{card.objection_id}: {claim}"


# --------------------------------------------------------------------------- #
# Written
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_written_is_pasteable_length(card):
    words = len(card.written.split())
    assert WRITTEN_MIN_WORDS <= words <= WRITTEN_MAX_WORDS, (
        f"{card.objection_id} written is {words} words"
    )


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_written_is_prose_not_a_bullet_dump(card):
    assert not card.written.lstrip().startswith(("-", "*", "1."))
    assert "\n" not in card.written
    assert card.written.rstrip().endswith(".")


# --------------------------------------------------------------------------- #
# Discovery question and next step
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_discovery_question_is_exactly_one_question(card):
    assert card.discovery_question.rstrip().endswith("?")
    assert card.discovery_question.count("?") == 1
    assert 6 <= len(card.discovery_question.split()) <= 40, card.objection_id


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_next_step_is_an_ask_not_a_question(card):
    assert card.next_step
    assert not card.next_step.rstrip().endswith("?")
    assert card.next_step[0].isupper()


# --------------------------------------------------------------------------- #
# No invented citations, no guarantees
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_card_body_carries_no_url(card):
    for body in (card.spoken, card.written, card.discovery_question, card.next_step):
        assert "http" not in body.lower()
        assert "www." not in body.lower()


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_card_body_has_no_control_characters(card):
    for body in (card.spoken, card.written, card.discovery_question, card.next_step):
        assert not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", body)


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_no_card_promises_a_compliance_outcome(card):
    body = f"{card.spoken} {card.written} {card.next_step}".lower()
    for promise in (
        "we guarantee",
        "guarantees compliance",
        "is compliant",
        "we are compliant",
        "guaranteed compliance",
        "you will not be fined",
        "no risk of",
        "zero risk",
        "legally binding",
    ):
        assert promise not in body, f"{card.objection_id}: {promise}"


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_legal_boundary_language_is_present_where_it_matters(card):
    body = f"{card.spoken} {card.written}".lower()
    assert "counsel" in body, card.objection_id


# --------------------------------------------------------------------------- #
# Sources
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_card_cites_both_acts_with_pinpoints(card):
    instruments = [source.instrument for source in card.sources]
    assert len(card.sources) == 2, card.objection_id
    assert any("2024/1689" in instrument for instrument in instruments)
    assert any("2026/1744" in instrument for instrument in instruments)
    for source in card.sources:
        assert LOCATOR_RE.search(source.locator), f"{card.objection_id}: {source.locator}"
        assert len(source.locator) > 20, f"{card.objection_id}: locator too vague"
        assert source.reference_id
        assert not source.reference_id.upper().startswith("EURLEX-")


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_source_urls_are_the_stable_eli_permalinks(card):
    for source in card.sources:
        assert source.url in {AI_ACT_URL, OMNIBUS_URL}
        assert source.url.endswith("/oj")


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_every_source_records_verification_and_counsel_state(card):
    for source in card.sources:
        assert source.verification in {"verified", "unverified", "contested"}
        assert len(source.verification_note) > 40, source.reference_id
        assert source.counsel_status == "pending"


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_base_act_pinpoints_are_not_left_unverified(card):
    """Base-Act locators were read from the 2024/1689 text, so not 'unverified'.

    They may still be `contested`: review found three base-Act locators that named
    the wrong annex or chapter, which is a different and stronger objection than
    "not checked yet", and it must stay visible rather than being normalised
    back to `verified`.
    """
    base = [source for source in card.sources if "2024/1689" in source.instrument]
    assert base, card.objection_id
    assert all(source.verification != "unverified" for source in base), card.objection_id


def test_every_contested_pinpoint_names_the_counsel_row_that_settles_it():
    """A contested citation with no owner is just an unverified one with a
    worse name."""
    contested = [
        source
        for card in APPROVED_CARDS
        for source in card.sources
        if source.verification == "contested"
    ]
    assert contested, "expected the known-wrong pinpoints to stay flagged"
    for source in contested:
        assert "CD-" in source.verification_note, source.reference_id
        assert source.counsel_status == "pending"


def test_2026_amendment_pinpoints_are_specific_about_verification():
    omnibus = [
        source
        for card in APPROVED_CARDS
        for source in card.sources
        if "2026/1744" in source.instrument
    ]
    assert len(omnibus) == 15
    unverified = [source for source in omnibus if source.verification == "unverified"]
    verified = [source for source in omnibus if source.verification == "verified"]
    # Both states are present on purpose: confirmed pinpoints and pinpoints counsel
    # must still check against the consolidated text.
    assert unverified, "expected some amendment pinpoints to be flagged unverified"
    assert verified, "expected some amendment pinpoints to be confirmed"
    for source in omnibus:
        if source.verification == "unverified":
            assert "counsel must confirm" in source.verification_note.lower()


def test_cards_whose_text_depends_on_the_amendment_name_it_explicitly():
    """Cards that state an amended position must cite the amending act by number."""
    for objection_id in ("1.1", "1.2", "2.1", "3.1", "6.1", "7.1"):
        card = CARDS_BY_ID[objection_id]
        assert "2026/1744" in card.written, objection_id


# --------------------------------------------------------------------------- #
# Routing surface
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_keywords_are_lowercase_and_trimmed(card):
    assert len(card.keywords) >= 5, card.objection_id
    assert len(set(card.keywords)) == len(card.keywords), card.objection_id
    for keyword in card.keywords:
        assert keyword == keyword.casefold(), f"{card.objection_id}: {keyword}"
        assert keyword == keyword.strip(), f"{card.objection_id}: {keyword}"
        assert keyword, f"{card.objection_id}: empty keyword"
        # Word-boundary matching means a keyword with an internal regex-active
        # character other than a space or a hyphen would never match cleanly.
        assert re.fullmatch(r"[a-z0-9%.&/'\- ]+", keyword), f"{card.objection_id}: {keyword}"


@pytest.mark.parametrize("card", APPROVED_CARDS, ids=ALL_IDS)
def test_role_affinity_values_are_known(card):
    for role in card.roles:
        assert role in {"provider", "deployer"}, card.objection_id
