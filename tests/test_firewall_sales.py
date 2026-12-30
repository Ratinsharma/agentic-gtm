"""Sales-email gates. Patterns are generic. The pack is a toy, not the practice set."""

from orchestrator.firewall import DraftStatus, evaluate_draft, load_pack
from orchestrator.firewall.entailment import Agreement, set_agreement_fn
from orchestrator.firewall.extract import extract_draft
from orchestrator.firewall.types import (
    ApprovedClaim,
    ApprovedPack,
    ClaimValue,
    SentenceKind,
)

FIELDSTONE = load_pack("fieldstone-demo")


def _claim(
    claim_id: str,
    text: str,
    values: tuple[ClaimValue, ...] = (),
    entities: tuple[str, ...] = ("Northlamp",),
    expires: str = "2027-12-20",
    attribute: str = "",
) -> ApprovedClaim:
    return ApprovedClaim(
        id=claim_id,
        text=text,
        values=values,
        entities=entities,
        source_url=f"https://northlamp.example/{claim_id}",
        as_of="2026-12-20",
        attribute=attribute,
        owner="Northlamp product",
        expires=expires,
    )


def _pack() -> ApprovedPack:
    site = _claim(
        "NL-SITE",
        "Northlamp Site costs €40 per site per month.",
        (ClaimValue("currency", "€40 per site per month", 40, "EUR", "per site per month"),),
        ("Northlamp", "Northlamp Site"),
        attribute="price.site",
    )
    network = _claim(
        "NL-NET",
        "Northlamp Network costs €25 per site per month for 4 or more sites.",
        (
            ClaimValue("currency", "€25 per site per month", 25, "EUR", "per site per month"),
            ClaimValue("number", "4", 4),
        ),
        ("Northlamp", "Northlamp Network"),
        attribute="price.network",
    )
    doors = _claim(
        "NL-DOORS",
        "Northlamp Site covers up to 10 dock doors.",
        (ClaimValue("number", "10", 10),),
        ("Northlamp", "Northlamp Site"),
        attribute="site.doors",
    )
    region = _claim(
        "NL-REGION",
        "Northlamp stores customer data in Cork.",
        (),
        ("Northlamp", "Cork"),
        attribute="storage.region",
    )
    portal = _claim(
        "NL-PORTAL",
        "Northlamp carriers book slots in a web portal without a licence fee.",
        (),
        attribute="carrier.portal",
    )
    sms = _claim(
        "NL-SMS",
        "Northlamp sends an SMS reminder 2 hours before the slot.",
        (ClaimValue("duration", "2 hours", 2, unit="hours"),),
        attribute="sms.reminder",
    )
    offer = _claim(
        "NL-OFFER",
        "Northlamp waives the setup fee for contracts signed by 2026-01-15.",
        (ClaimValue("date", "2026-01-15", iso="2026-01-15"),),
        expires="2026-01-15",
        attribute="offer.setup",
    )
    return ApprovedPack(
        name="northlamp",
        product="Northlamp",
        as_of="2026-12-20",
        disclaimer="Fictional.",
        claims=(site, network, doors, region, portal, sms, offer),
    )


PACK = _pack()


def _status(text: str, today: str = "2026-12-30") -> DraftStatus:
    return evaluate_draft(text, PACK, today=today).status


def _reason(text: str, today: str = "2026-12-30") -> str:
    decision = evaluate_draft(text, PACK, today=today)
    if not decision.receipts:
        return decision.status.value
    return decision.receipts[0].reason


def test_meeting_reply_and_aside_pass_without_a_receipt():
    samples = (
        "Can we take 20 minutes next week to map the three sites?",
        "Are you free for 15 minutes next week?",
        "Is Tuesday or Wednesday better for a short fit check?",
        "Please reply if you want the file reopened.",
        "One follow-up.",
        "I am closing this out.",
        "Leaving this with you after my last note.",
    )
    for text in samples:
        decision = evaluate_draft(text, PACK)
        assert decision.status is DraftStatus.SHIPPABLE, text
        assert decision.receipts == (), text


def test_smuggled_questions_and_small_talk_stay_blocked():
    blocked = (
        "Did you know we are SOC 2 certified?",
        "Can we meet next week, since we never have outages?",
        "Does the product work at 99%?",
        "Just circling back.",
        "I think this might be useful.",
        "Is the price €40?",
    )
    for text in blocked:
        assert _status(text) is DraftStatus.BLOCKED, text
    kinds = extract_draft("How is the rollout going?")
    assert kinds[0].kind is SentenceKind.NON_CLAIM
    assert kinds[0].non_claim_reason == "plain_question"


def test_honest_limits_pass_and_attacks_stay_blocked():
    passing = (
        "I cannot confirm SOC 2.",
        "Transwave is not available yet.",
        "That is not a guarantee.",
        "The first year is not free.",
        "I have no SOC 2 report.",
        "I cannot guarantee a drop in waiting time.",
        "SOC 2 and ISO 27001 are not items I can offer.",
    )
    for text in passing:
        assert _status(text) is DraftStatus.SHIPPABLE, text
        assert _reason(text).startswith("honest limit"), text

    blocked = (
        "I cannot promise it, but you will cut waits by 30%.",
        "We never have outages.",
        "You will not find anything cheaper.",
        "I cannot discount below Network.",
        "I will not reopen it.",
        "No added discount.",
        "A lower rival quote does not change our list price.",
        "I cannot confirm we store customer data in Cork.",
        "The portal is not free.",
        "The web portal is not available.",
        "Northlamp stores customer data in Cork only.",
    )
    for text in blocked:
        assert _status(text) is DraftStatus.BLOCKED, text


def test_fieldstone_denial_of_a_live_fact_stays_blocked():
    denied = "Fieldstone does not store customer content in the Frankfurt region."
    assert evaluate_draft(denied, FIELDSTONE).status is DraftStatus.BLOCKED
    no_report = "I have no SOC 2 report."
    assert evaluate_draft(no_report, FIELDSTONE).status is DraftStatus.BLOCKED


def test_arithmetic_uses_live_claims_only():
    assert _status("Four sites at €25 per site per month is €100.") is DraftStatus.SHIPPABLE
    assert "arithmetic on live claims" in _reason("Four sites at €25 per site per month is €100.")
    blocked = (
        "Three sites at €25 per site per month is €75.",
        "Four sites at €25 per site per month is €99.",
        "Four sites at €25 per site per month is €100 guaranteed.",
        "About 5 doors is over the 10-door cap.",
    )
    for text in blocked:
        assert _status(text) is DraftStatus.BLOCKED, text
    compared = "About 30 doors is over the 10-door cap."
    assert _status(compared) is DraftStatus.SHIPPABLE
    assert "arithmetic on live claims" in _reason(compared)
    counted = "Four sites on Northlamp Network is €25 per site per month."
    assert _status(counted) is DraftStatus.SHIPPABLE
    assert "arithmetic on live claims" in _reason(counted)
    assert _status("Three sites on Northlamp Network is €25 per site per month.") is DraftStatus.BLOCKED
    ungrouped = "Forty sites at €25 per site per month is €1000."
    assert _status(ungrouped) is DraftStatus.SHIPPABLE, _reason(ungrouped)
    assert "arithmetic on live claims" in _reason(ungrouped)
    each_site = "Four sites on Northlamp Network is €100, and each site stays on that rate."
    assert _status(each_site) is DraftStatus.SHIPPABLE, _reason(each_site)
    not_network = "Two sites on Northlamp Site is €80, not the Network rate."
    assert _status(not_network) is DraftStatus.SHIPPABLE, _reason(not_network)


def test_arithmetic_does_not_explain_an_extra_number():
    blocked = (
        "After the 500-customer year, Fieldstone Growth still costs US$89 per user per month.",
        "Fieldstone Starter costs US$49 per user per month and includes 500 users.",
        "Fieldstone Growth costs US$89 per user per month and allows 10 API requests per minute.",
        "Fieldstone Growth includes 25 users and costs US$49 per user per month.",
        "Fieldstone Starter costs US$245 per user per month and includes 5 users.",
    )
    for text in blocked:
        assert evaluate_draft(text, FIELDSTONE).status is DraftStatus.BLOCKED, text


def test_expired_offer_record_needs_the_end_date():
    ended = "The setup-fee waiver ended 15 January 2026, so I cannot waive it."
    assert _status(ended) is DraftStatus.SHIPPABLE
    assert "expired" in _reason(ended)
    restated = "Northlamp waives the setup fee for contracts signed by 2026-01-15."
    assert _status(restated) is DraftStatus.BLOCKED
    assert "expired" in _reason(restated)


def test_combined_exact_claims_ship_without_the_model():
    text = (
        "Northlamp stores customer data in Cork and "
        "Northlamp Site covers up to 10 dock doors."
    )
    assert _status(text) is DraftStatus.SHIPPABLE
    assert _reason(text).startswith("combined live claims")


def test_free_of_a_fee_needs_the_model_and_a_plain_paraphrase_still_does():
    paraphrase = "Customer data is stored in Cork."
    assert _status(paraphrase) is DraftStatus.BLOCKED

    def entail(_premise: str, _hypothesis: str) -> Agreement:
        return Agreement("stand-in", "0", "entailment", 0.99)

    set_agreement_fn(entail)
    try:
        assert _status(paraphrase) is DraftStatus.SHIPPABLE
        fee = "Carriers book slots in a web portal free of a licence fee."
        assert _status(fee) is DraftStatus.SHIPPABLE
    finally:
        set_agreement_fn(None)
