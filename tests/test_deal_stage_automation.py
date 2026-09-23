"""Deal stage automation tests (workflows.deal_stage_automation).

Behavior under test (post-T18): deals persist to data_dir as one JSON file
per deal, closed_lost is reachable via a deal_lost trigger from any active
stage, unknown triggers raise UnknownTriggerError (a ValueError), and the
forecast estimates unset deal values at DEFAULT_DEAL_VALUE. Silent no-ops
are retained only for valid triggers on the wrong stage and on terminal
stages.
"""
import pytest

from workflows.deal_stage_automation import DealStageAutomator

HAPPY_PATH = [
    ("identified", "research_complete", "researched"),
    ("researched", "connection_accepted", "connected"),
    ("connected", "first_message_sent", "messaged"),
    ("messaged", "positive_reply", "replied"),
    ("replied", "meeting_booked", "call_booked"),
    ("call_booked", "call_completed", "call_completed"),
    ("call_completed", "positive_call", "opportunity"),
    ("opportunity", "proposal_sent", "proposal"),
    ("proposal", "negotiation_started", "negotiation"),
    ("negotiation", "verbal_commit", "closed_won"),
]


@pytest.fixture
def automator(tmp_path):
    return DealStageAutomator(str(tmp_path / "deals"))


def test_constructor_creates_data_dir(tmp_path):
    target = tmp_path / "nested" / "deals"
    a = DealStageAutomator(str(target))
    assert a.data_dir.is_dir()


def test_create_deal_starts_at_identified(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    assert deal["stage"] == "identified"
    assert deal["company"] == "Acme"
    assert deal["contact"] == "jane@acme.io"
    assert deal["value"] == 0
    assert deal["probability"] == 0
    assert deal["history"] == []
    assert deal["source"] == "ai_swarm"
    assert deal["next_actions"] == DealStageAutomator.TRANSITION_RULES["identified"][
        "auto_actions"
    ]


def test_create_deal_custom_source(automator):
    deal = automator.create_deal("Acme", "jane@acme.io", source="manual")
    assert deal["source"] == "manual"


def test_create_deal_id_format(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    assert deal["id"].startswith("deal_")
    suffix = deal["id"][len("deal_"):]
    assert len(suffix) == 14
    assert suffix.isdigit()


def test_valid_transition_advances_stage(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    out = automator.transition(deal["id"], "research_complete")
    assert out is not None
    assert out["stage"] == "researched"
    assert out["updated_at"] >= out["created_at"]


def test_valid_transition_records_history(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    automator.transition(deal["id"], "research_complete", notes="scraped site")
    assert len(deal["history"]) == 1
    entry = deal["history"][0]
    assert entry["from"] == "identified"
    assert entry["to"] == "researched"
    assert entry["trigger"] == "research_complete"
    assert entry["notes"] == "scraped site"
    assert entry["timestamp"]


def test_valid_transition_updates_next_actions(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    automator.transition(deal["id"], "research_complete")
    assert deal["next_actions"] == DealStageAutomator.TRANSITION_RULES["researched"][
        "auto_actions"
    ]


def test_happy_path_reaches_closed_won(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    for stage, trigger, expected_next in HAPPY_PATH:
        assert deal["stage"] == stage
        deal = automator.transition(deal["id"], trigger)
        assert deal["stage"] == expected_next
    assert deal["stage"] == "closed_won"
    assert len(deal["history"]) == len(HAPPY_PATH)
    assert deal["next_actions"] == []


def test_unknown_trigger_on_terminal_stage_raises(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    deal["stage"] = "closed_won"
    with pytest.raises(ValueError):
        automator.transition(deal["id"], "not_a_real_trigger")


def test_wrong_stage_trigger_currently_silent_noop(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    out = automator.transition(deal["id"], "connection_accepted")
    assert out is not None
    assert out["stage"] == "identified"
    assert out["history"] == []


def test_missing_deal_returns_none(automator):
    assert automator.transition("deal_does_not_exist", "research_complete") is None


def test_terminal_stage_has_no_rules(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    deal["stage"] = "closed_won"
    out = automator.transition(deal["id"], "verbal_commit")
    assert out is not None
    assert out["stage"] == "closed_won"
    assert out["history"] == []


def test_pipeline_contains_every_stage(automator):
    pipeline = automator.get_pipeline()
    assert list(pipeline) == DealStageAutomator.STAGES
    assert all(deals == [] for deals in pipeline.values())


def test_pipeline_groups_deals_by_stage(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    pipeline = automator.get_pipeline()
    assert pipeline["identified"] == [deal]
    automator.transition(deal["id"], "research_complete")
    pipeline = automator.get_pipeline()
    assert pipeline["identified"] == []
    assert pipeline["researched"] == [deal]


def test_forecast_empty_pipeline_is_zero(automator):
    assert automator.get_forecast() == {
        "total_pipeline": 0,
        "weighted_forecast": 0,
        "deal_count": 0,
        "by_stage": {},
    }


def test_forecast_weights_known_value_by_stage_probability(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    deal["value"] = 1000
    forecast = automator.get_forecast()
    assert forecast["total_pipeline"] == 1000
    assert forecast["weighted_forecast"] == 50.0
    assert forecast["deal_count"] == 1
    assert forecast["by_stage"] == {"identified": 1}


def test_forecast_closed_lost_weights_zero(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    deal["value"] = 100
    deal["stage"] = "closed_lost"
    forecast = automator.get_forecast()
    assert forecast["total_pipeline"] == 100
    assert forecast["weighted_forecast"] == 0
    assert forecast["by_stage"] == {"closed_lost": 1}


def test_unknown_trigger_should_raise(automator):
    deal = automator.create_deal("Acme", "jane@acme.io")
    with pytest.raises(ValueError):
        automator.transition(deal["id"], "not_a_real_trigger")


def test_closed_lost_is_reachable_via_transition_rules():
    targets = {rule["next"] for rule in DealStageAutomator.TRANSITION_RULES.values()}
    assert "closed_lost" in targets


def test_deal_persisted_to_disk(automator):
    automator.create_deal("Acme", "jane@acme.io")
    assert any(path.is_file() for path in automator.data_dir.rglob("*"))


def test_forecast_nonzero_for_new_deal(automator):
    automator.create_deal("Acme", "jane@acme.io")
    forecast = automator.get_forecast()
    assert forecast["total_pipeline"] > 0
    assert forecast["weighted_forecast"] > 0
