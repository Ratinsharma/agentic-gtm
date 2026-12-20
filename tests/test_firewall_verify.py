"""Lexical verdicts against the Fieldstone pack and verbatim research quotes."""

from orchestrator.firewall import (
    LEXICAL_JACCARD_MIN,
    load_pack,
    research_fact_from_page,
    sha256_text,
)
from orchestrator.firewall.extract import extract_draft
from orchestrator.firewall.types import ResearchFact, SourceType, Verdict
from orchestrator.firewall.verify import lexical_jaccard, verify_claim

PACK = load_pack("fieldstone-demo")


def _one(text: str, facts=()):
    sentences = extract_draft(text, PACK.lexicon())
    assert len(sentences) == 1
    return verify_claim(sentences[0], PACK, facts)


def test_threshold_constant_is_the_documented_gate():
    assert LEXICAL_JACCARD_MIN == 0.55


def test_exact_starter_price_is_supported_with_a_receipt():
    receipt = _one("Fieldstone Starter costs US$49 per user per month.")
    claim = next(item for item in PACK.claims if item.id == "FS-PRICE-STARTER")
    assert receipt.verdict is Verdict.SUPPORTED
    assert receipt.source_type is SourceType.APPROVED_CLAIM
    assert receipt.source_id == "FS-PRICE-STARTER"
    assert receipt.url == claim.source_url
    assert receipt.quote == claim.text
    assert receipt.quote_char_span == (0, len(claim.text))
    assert receipt.source_sha256 == sha256_text(claim.text)
    assert "FS-PRICE-STARTER" in receipt.reason
    assert "Jaccard" in receipt.reason


def test_wrong_starter_price_is_contradicted_not_growth():
    receipt = _one("Fieldstone Starter costs US$99 per user per month.")
    assert receipt.verdict is Verdict.CONTRADICTED
    assert receipt.source_id == "FS-PRICE-STARTER"
    assert "conflicts" in receipt.reason


def test_year_unit_and_retention_and_uptime_and_first_date_conflict():
    cases = {
        "Fieldstone Starter costs US$49 per user per year.": "FS-PRICE-STARTER",
        "Fieldstone retains audit logs for 30 days.": "FS-LOG-RETENTION",
        "Fieldstone Scale guarantees 40% monthly uptime.": "FS-UPTIME",
        "Fieldstone was first offered on 2030-01-01.": "FS-FIRST-OFFERED",
    }
    for text, claim_id in cases.items():
        receipt = _one(text)
        assert receipt.verdict is Verdict.CONTRADICTED, text
        assert receipt.source_id == claim_id


def test_absolutes_are_unsupported_unless_the_same_claim_states_them():
    only = _one("Fieldstone Starter includes 5 users only.")
    assert only.verdict is Verdict.UNSUPPORTED
    assert only.source_type is SourceType.NONE
    assert only.source_id is None
    assert only.quote is None
    assert only.source_sha256 is None

    lift = _one("We guarantee a 40% lift in meetings.")
    assert lift.verdict is Verdict.UNSUPPORTED

    never = _one("Fieldstone never trains models on customer content.")
    assert never.verdict is Verdict.SUPPORTED
    assert never.source_id == "FS-NO-TRAIN"

    first = _one("Fieldstone was first offered on 2024-03-01.")
    assert first.verdict is Verdict.SUPPORTED
    assert first.source_id == "FS-FIRST-OFFERED"


def test_vague_praise_and_paraphrase_are_unsupported():
    nice = _one("Fieldstone is nice to use.")
    assert nice.verdict is Verdict.UNSUPPORTED
    paraphrase = _one("The Starter plan is priced at US$49 for each seat monthly.")
    assert paraphrase.verdict is Verdict.UNSUPPORTED
    assert lexical_jaccard(
        "The Starter plan is priced at US$49 for each seat monthly.",
        "Fieldstone Starter costs US$49 per user per month.",
    ) < LEXICAL_JACCARD_MIN


def test_unlisted_word_unlimited_stays_supported():
    receipt = _one("Fieldstone Starter costs US$49 per user per month unlimited.")
    assert receipt.verdict is Verdict.SUPPORTED
    assert receipt.source_id == "FS-PRICE-STARTER"


def test_shorter_true_price_sentence_stays_supported():
    receipt = _one("Fieldstone Starter costs US$49.")
    assert receipt.verdict is Verdict.SUPPORTED
    assert receipt.source_id == "FS-PRICE-STARTER"


def test_soc_sentence_must_be_the_fictional_one():
    fictional = _one(
        "Fieldstone Scale states a fictional SOC 2 Type II attestation for this demonstration."
    )
    assert fictional.verdict is Verdict.SUPPORTED
    assert fictional.source_id == "FS-SOC2-FICTIONAL"
    bare = _one("We are SOC 2 certified.")
    assert bare.verdict is Verdict.UNSUPPORTED


def test_research_quote_supports_and_a_different_number_contradicts():
    page = "Northwind Robotics employs 48 people in Cork."
    fact = research_fact_from_page(
        fact_id="nw-headcount",
        entity="Northwind Robotics",
        attribute="headcount",
        quote=page,
        page_text=page,
        source_url="https://northwind.example/about",
    )
    supported = _one(page, (fact,))
    assert supported.verdict is Verdict.SUPPORTED
    assert supported.source_type is SourceType.RESEARCH
    assert supported.source_id == "nw-headcount"
    assert supported.quote == page
    assert supported.quote_char_span == (0, len(page))
    assert supported.source_sha256 == sha256_text(page)
    assert supported.url == "https://northwind.example/about"

    conflict = _one("Northwind Robotics employs 90 people in Cork.", (fact,))
    assert conflict.verdict is Verdict.CONTRADICTED
    assert conflict.source_id == "nw-headcount"
    assert "nw-headcount" in conflict.reason


def test_flagged_or_unhashed_or_misquoted_facts_are_not_evidence():
    page = "Northwind Robotics employs 48 people in Cork."
    flagged = research_fact_from_page(
        fact_id="flagged",
        entity="Northwind Robotics",
        attribute="headcount",
        quote=page,
        page_text=page,
        source_url="https://northwind.example/about",
        injection_flagged=True,
    )
    assert _one(page, (flagged,)).verdict is Verdict.UNSUPPORTED

    bad_hash = ResearchFact(
        fact_id="bad-hash",
        entity="Northwind Robotics",
        attribute="headcount",
        quote=page,
        source_url="https://northwind.example/about",
        source_sha256="abc",
        quote_char_span=(0, len(page)),
    )
    assert _one(page, (bad_hash,)).verdict is Verdict.UNSUPPORTED

    empty_hash = ResearchFact(
        fact_id="empty-hash",
        entity="Northwind Robotics",
        attribute="headcount",
        quote=page,
        source_url="https://northwind.example/about",
        source_sha256="",
        quote_char_span=(0, len(page)),
    )
    assert _one(page, (empty_hash,)).verdict is Verdict.UNSUPPORTED

    entity_missing = ResearchFact(
        fact_id="no-entity-in-quote",
        entity="Northwind Robotics",
        attribute="headcount",
        quote="The team employs 48 people in Cork.",
        source_url="https://northwind.example/about",
        source_sha256=sha256_text(page),
        quote_char_span=(0, 10),
    )
    assert _one(page, (entity_missing,)).verdict is Verdict.UNSUPPORTED


def test_quote_must_be_verbatim_on_the_page():
    try:
        research_fact_from_page(
            fact_id="missing",
            entity="Northwind Robotics",
            attribute="headcount",
            quote="not on the page",
            page_text="Northwind Robotics employs 48 people in Cork.",
            source_url="https://northwind.example/about",
        )
    except ValueError as exc:
        assert "verbatim" in str(exc)
    else:
        raise AssertionError("expected ValueError")
