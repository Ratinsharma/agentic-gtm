"""A draft ships only when every claim sentence is supported. Errors block."""

import random

import pytest

from orchestrator.firewall import DraftStatus, Verdict, evaluate_draft, load_pack
from orchestrator.firewall import policy as policy_module

PACK = load_pack("fieldstone-demo")

CLEAN = """Hello Maya,

Fieldstone Starter costs US$49 per user per month.
Fieldstone never trains models on customer content.
Let me know a time that works.

Best regards"""

WORKED = """Hello Maya,

Fieldstone Starter costs US$49 per user per month.
Fieldstone Starter costs US$99 per user per month.
We guarantee a 40% lift in meetings.

Thanks"""


def test_clean_draft_is_shippable_and_silence_is_shippable():
    decision = evaluate_draft(CLEAN, PACK)
    assert decision.status is DraftStatus.SHIPPABLE
    assert decision.blocked == ()
    assert decision.fail_closed is False
    assert all(receipt.verdict is Verdict.SUPPORTED for receipt in decision.receipts)
    assert evaluate_draft("   \n", PACK).status is DraftStatus.SHIPPABLE
    assert evaluate_draft("", PACK).status is DraftStatus.SHIPPABLE
    only_courtesy = evaluate_draft("Hello Maya,\n\nIs the price US$49?\n\nBest regards", PACK)
    assert only_courtesy.status is DraftStatus.BLOCKED
    assert any(receipt.claim_text == "Is the price US$49?" for receipt in only_courtesy.blocked)


def test_worked_example_blocks_the_wrong_price_and_the_lift():
    decision = evaluate_draft(WORKED, PACK)
    assert decision.status is DraftStatus.BLOCKED
    blocked = {receipt.claim_text: receipt for receipt in decision.blocked}
    assert blocked["Fieldstone Starter costs US$99 per user per month."].verdict is Verdict.CONTRADICTED
    assert blocked["We guarantee a 40% lift in meetings."].verdict is Verdict.UNSUPPORTED
    assert "Fieldstone Starter costs US$49 per user per month." not in blocked


def test_circling_back_blocks_and_question_only_does_not():
    assert evaluate_draft("Just circling back.", PACK).status is DraftStatus.BLOCKED
    assert evaluate_draft("Is the price US$49?", PACK).status is DraftStatus.BLOCKED


def test_adding_an_unsupported_number_blocks_every_shippable_draft():
    bases = [CLEAN]
    bases.extend(f"Hello Maya,\n\n{claim.text}\n\nBest regards" for claim in PACK.claims)
    for base in bases:
        assert evaluate_draft(base, PACK).status is DraftStatus.SHIPPABLE
    amounts = [number for number in range(20, 80) if number not in {25, 49}]
    rng = random.Random(2026)
    for base in bases:
        for _ in range(8):
            number = rng.choice(amounts)
            poisoned = base + f"\nConversion sits at {number}%.\n"
            decision = evaluate_draft(poisoned, PACK)
            assert decision.status is DraftStatus.BLOCKED
            assert any(
                receipt.verdict is Verdict.UNSUPPORTED and f"{number}%" in receipt.claim_text
                for receipt in decision.blocked
            )


def test_fail_closed_when_extract_or_verify_raises(monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("extractor broke")

    monkeypatch.setattr(policy_module, "extract_draft", boom)
    decision = evaluate_draft(CLEAN, PACK)
    assert decision.status is DraftStatus.BLOCKED
    assert decision.fail_closed is True
    assert len(decision.blocked) == 1
    assert decision.receipts == decision.blocked
    assert decision.blocked[0].verdict is Verdict.UNSUPPORTED
    assert decision.blocked[0].reason == "firewall internal error: RuntimeError"
    assert decision.blocked[0].claim_text == "(firewall internal error)"
    assert decision.error is not None
    assert "RuntimeError" in decision.error
    assert CLEAN not in decision.error
    assert CLEAN not in decision.blocked[0].reason
    assert CLEAN not in decision.blocked[0].claim_text

    monkeypatch.setattr(policy_module, "extract_draft", policy_module.extract_draft)

    def verify_boom(*_args, **_kwargs):
        raise RuntimeError("verifier broke")

    monkeypatch.setattr(policy_module, "verify_sentences", verify_boom)
    decision = evaluate_draft(CLEAN, PACK)
    assert decision.fail_closed is True
    assert "RuntimeError" in (decision.error or "")


def test_non_string_draft_and_bad_pack_fail_closed():
    decision = evaluate_draft(None, PACK)  # type: ignore[arg-type]
    assert decision.status is DraftStatus.BLOCKED
    assert decision.fail_closed is True
    assert "TypeError" in (decision.error or "")

    decision = evaluate_draft(CLEAN, None)  # type: ignore[arg-type]
    assert decision.fail_closed is True
    assert "TypeError" in (decision.error or "")


def test_a_generator_of_facts_is_not_consumed_twice():
    page = "Northwind Robotics employs 48 people in Cork."
    from orchestrator.firewall import research_fact_from_page

    fact = research_fact_from_page(
        fact_id="nw-headcount",
        entity="Northwind Robotics",
        attribute="headcount",
        quote=page,
        page_text=page,
        source_url="https://northwind.example/about",
        human_confirmed=True,
    )
    decision = evaluate_draft(page, PACK, (fact for _ in range(1)))
    assert decision.fail_closed is False
    assert decision.status is DraftStatus.SHIPPABLE
    assert decision.receipts[0].source_id == "nw-headcount"


def test_greeting_question_and_signoff_only_is_shippable():
    draft = "Hello Maya,\n\nHow is the rollout going?\n\nBest regards"
    decision = evaluate_draft(draft, PACK)
    assert decision.status is DraftStatus.SHIPPABLE
    assert decision.fail_closed is False
    assert decision.blocked == ()
    assert decision.receipts == ()


def test_non_claims_are_absent_from_the_blocked_list():
    decision = evaluate_draft(WORKED, PACK)
    blocked = {receipt.claim_text for receipt in decision.blocked}
    assert decision.status is DraftStatus.BLOCKED
    assert "Hello Maya," not in blocked
    assert "Thanks" not in blocked
    assert all(receipt.verdict is not Verdict.SUPPORTED for receipt in decision.blocked)


def test_fail_closed_typeerror_names_the_exception_type():
    decision = evaluate_draft(None, PACK)  # type: ignore[arg-type]
    assert decision.blocked[0].reason == "firewall internal error: TypeError"
    assert decision.blocked[0].source_type.value == "none"
    payload = decision.to_dict()
    assert payload["status"] == "BLOCKED"
    assert payload["blocked"][0]["reason"] == "firewall internal error: TypeError"


def test_policy_decision_dict_shape():
    decision = evaluate_draft("Just circling back.", PACK)
    payload = decision.to_dict()
    assert payload["status"] == "BLOCKED"
    assert payload["fail_closed"] is False
    assert payload["blocked"][0]["verdict"] == "UNSUPPORTED"
    assert payload["blocked"][0]["source_type"] == "none"


@pytest.mark.parametrize(
    "draft",
    [claim.text for claim in PACK.claims],
)
def test_each_approved_sentence_ships_on_its_own(draft: str):
    decision = evaluate_draft(draft, PACK)
    assert decision.status is DraftStatus.SHIPPABLE, decision.to_dict()
