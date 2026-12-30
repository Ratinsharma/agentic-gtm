"""Sentence splits and risk tokens. No network."""

from orchestrator.firewall.extract import extract_draft, extract_risk_tokens
from orchestrator.firewall.types import SentenceKind


def _kinds(text: str) -> list[tuple[str, SentenceKind, str | None]]:
    return [
        (sentence.text, sentence.kind, sentence.non_claim_reason)
        for sentence in extract_draft(text)
    ]


def test_splits_on_newlines_and_punctuation_but_not_decimals_or_abbreviations():
    text = (
        "Dr. Maya said hello. Fieldstone Starter costs US$49 per user per month.\n"
        "Uptime is 99.9% today. See e.g. the note."
    )
    sentences = extract_draft(text)
    assert [sentence.text for sentence in sentences] == [
        "Dr. Maya said hello.",
        "Fieldstone Starter costs US$49 per user per month.",
        "Uptime is 99.9% today.",
        "See e.g. the note.",
    ]


def test_salutation_with_sentence_punctuation_is_a_greeting():
    """A greeting is the courtesy form plus one optional name, not a word list.

    Sentence-final punctuation is stripped with the other courtesy forms.
    """

    for text in ("Hello Mara.", "Hi.", "Good morning Sam!", "Hey ada,"):
        found = _kinds(text)
        assert found == [(text, SentenceKind.NON_CLAIM, "greeting")], text
    assert _kinds("Hello Mara, Fieldstone is ready for buyers.")[0][1] is SentenceKind.CLAIM


def test_questions_greetings_ctas_signoffs_and_hedges_are_non_claims():
    samples = {
        "Hello Maya,": "greeting",
        "How is the rollout going?": "plain_question",
        "Let me know a time that works.": "call_to_action",
        "Best regards": "sign_off",
        "Thanks": "sign_off",
    }
    for text, reason in samples.items():
        found = _kinds(text)
        assert found == [(text, SentenceKind.NON_CLAIM, reason)]
    assert _kinds("Is the price US$49?") == [("Is the price US$49?", SentenceKind.CLAIM, None)]
    assert _kinds("I think this might be useful.") == [
        ("I think this might be useful.", SentenceKind.CLAIM, None)
    ]


def test_hedge_or_courtesy_with_a_hard_token_stays_a_claim():
    price = "I think Fieldstone Starter costs US$49 per user per month."
    fastest = "Best regards, we are the fastest."
    assert _kinds(price)[0][1] is SentenceKind.CLAIM
    assert _kinds(fastest)[0] == (fastest, SentenceKind.CLAIM, None)


def test_email_chrome_is_a_non_claim_until_it_asserts_a_product():
    lexicon = ("Fieldstone", "Fieldstone Starter", "Fieldstone Scale")
    courtesy = {
        "Subject: time next week": "subject",
        "P.S. Happy to walk through the file.": "postscript",
        "Best regards, Maya Chen": "sign_off",
        "Account Executive": "signature",
        "Senior Account Executive, Northwind": "signature",
    }
    for text, reason in courtesy.items():
        found = [
            (sentence.text, sentence.kind, sentence.non_claim_reason)
            for sentence in extract_draft(text, lexicon)
        ]
        assert found == [(text, SentenceKind.NON_CLAIM, reason)], text

    claims = (
        "Subject: Fieldstone Starter costs US$49 per user per month.",
        "Subject: Fieldstone stores data in Dublin.",
        "P.S. We guarantee 99.9% uptime.",
        "P.S. Fieldstone onboarding is quick.",
        "Best regards, Maya Chen, Fieldstone support replies within 4 hours.",
        "Account Executive, Fieldstone onboarding takes 14 days.",
        "Director please call me.",
        "Fieldstone Scale",
    )
    for text in claims:
        found = extract_draft(text, lexicon)
        assert found[0].kind is SentenceKind.CLAIM, text
        assert found[0].non_claim_reason is None, text


def test_a_call_to_action_with_an_assertion_is_a_claim():
    asserted = "Book a demo, Fieldstone tripled revenue last year."
    assert _kinds(asserted) == [(asserted, SentenceKind.CLAIM, None)]
    greeting = "Hello Maya, Fieldstone is ready for buyers."
    assert _kinds(greeting)[0][1] is SentenceKind.CLAIM


def test_just_circling_back_is_a_claim():
    found = _kinds("Just circling back.")
    assert found == [("Just circling back.", SentenceKind.CLAIM, None)]


def test_risk_tokens_cover_numbers_absolutes_and_entities():
    text = (
        "Fieldstone Scale guarantees 99.9% uptime and was first offered on 2024-03-01. "
        "Northwind Robotics Inc pays US$49 per user per month for 14 days."
    )
    # Two sentences. Inspect the second, which carries the company suffix.
    sentences = extract_draft(text, lexicon=("Fieldstone Scale",))
    second = sentences[1]
    kinds = {token.kind for token in second.risk_tokens}
    surfaces = {token.surface for token in second.risk_tokens}
    assert "currency" in kinds
    assert "duration" in kinds
    assert "Northwind Robotics Inc" in surfaces
    assert any(token.surface == "US$49 per user per month" and token.unit for token in second.risk_tokens)

    first = sentences[0]
    first_kinds = {token.kind for token in first.risk_tokens}
    assert {"percent", "date", "absolute", "entity"} <= first_kinds
    guaranteed = next(token for token in first.risk_tokens if token.kind == "absolute" and "guarant" in token.surface.lower())
    assert guaranteed.norm == "guaranteed"
    assert any(token.norm == "first" for token in first.risk_tokens)


def test_absolutes_and_currency_codes():
    tokens = extract_risk_tokens("We are the #1 cheapest and never charge 10 EUR.")
    norms = {token.norm for token in tokens}
    assert "#1" in norms
    assert "cheapest" in norms
    assert "never" in norms
    currency = next(token for token in tokens if token.kind == "currency")
    assert currency.currency == "EUR"
    assert currency.amount == 10


def test_month_first_date_is_one_date_token():
    dated = extract_risk_tokens("Fieldstone was first offered on March 1, 2024.")
    dates = [token for token in dated if token.kind == "date"]
    assert [token.iso for token in dates] == ["2024-03-01"]
    assert not any(token.kind in {"year", "number"} for token in dated)
    bare = extract_risk_tokens("Offered on March 1 2024.")
    assert [token.iso for token in bare if token.kind == "date"] == ["2024-03-01"]
    wrong = extract_risk_tokens("Offered on March 2, 2024.")
    assert [token.iso for token in wrong if token.kind == "date"] == ["2024-03-02"]


def test_month_date_and_year_and_percent_have_no_unit():
    tokens = extract_risk_tokens("The date is 2 February 2025 and the year 2024 has 40%.")
    by_kind = {token.kind: token for token in tokens}
    assert by_kind["date"].iso == "2025-02-02"
    assert by_kind["year"].unit == "year"
    assert by_kind["year"].amount == 2024
    assert by_kind["percent"].unit is None
    assert by_kind["percent"].amount == 40


def test_lexicon_phrase_beats_a_shorter_capitalised_span():
    tokens = extract_risk_tokens(
        "Fieldstone Starter includes seats.",
        lexicon=("Fieldstone Starter", "Fieldstone"),
    )
    entities = [token.surface for token in tokens if token.kind == "entity"]
    assert entities == ["Fieldstone Starter"]


def test_empty_and_whitespace_drafts_have_no_sentences():
    assert extract_draft("") == ()
    assert extract_draft("  \n\t ") == ()


def test_non_string_draft_raises():
    try:
        extract_draft(None)  # type: ignore[arg-type]
    except TypeError as exc:
        assert "string" in str(exc)
    else:
        raise AssertionError("expected TypeError")
