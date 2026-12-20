"""DealIntelligence scoring math with fixture signals (SIMULATED demo module).

The module is hand-fed signals via add_signal(); there is no live ingestion.
These tests pin the deterministic scoring math: average strength, multi-signal
type bonus (0.1/type capped at 0.3), recency bonus (0.05/signal capped at 0.2),
and the hard cap of 1.0.
"""
from datetime import datetime, timedelta, timezone

import orchestrator.deal_intelligence as deal_intelligence
from orchestrator.deal_intelligence import AccountSignal, DealIntelligence

NOW = datetime.now(timezone.utc)


def _signal(account, signal_type, strength, days_old=0):
    return AccountSignal(
        account_name=account,
        signal_type=signal_type,
        strength=strength,
        source="fixture",
        details="fixture signal",
        timestamp=NOW - timedelta(days=days_old),
    )


def test_module_docstring_marks_simulated():
    assert "SIMULATED" in deal_intelligence.__doc__
    assert "add_signal" in deal_intelligence.__doc__


def test_empty_account_score():
    intel = DealIntelligence()
    assert intel.get_account_score("Unknown") == {"account": "Unknown", "score": 0, "signals": 0}
    assert intel.signals == []


def test_signal_timestamp_defaults_to_utc_now():
    signal = AccountSignal(
        account_name="Acme Analytics",
        signal_type="hiring",
        strength=0.5,
        source="fixture",
        details="no timestamp",
    )
    delta = datetime.now(timezone.utc) - signal.timestamp
    assert 0 <= delta.total_seconds() < 5
    assert signal.timestamp.tzinfo is not None


def test_single_recent_signal_score():
    """0.8 avg + 0.1 type bonus + 0.05 recency bonus = 0.95."""
    intel = DealIntelligence()
    intel.add_signal(_signal("Acme Analytics", "hiring", 0.8))

    score = intel.get_account_score("Acme Analytics")

    assert score == {
        "account": "Acme Analytics",
        "score": 0.95,
        "signals": 1,
        "signal_types": ["hiring"],
        "recent_signals": 1,
    }


def test_two_signal_types_bonus():
    """0.5 avg + 0.2 type bonus (2 types) + 0.1 recency (2 recent) = 0.8."""
    intel = DealIntelligence()
    intel.add_signal(_signal("Northwind Robotics", "hiring", 0.5))
    intel.add_signal(_signal("Northwind Robotics", "funding", 0.5))

    score = intel.get_account_score("Northwind Robotics")

    assert score["score"] == 0.8
    assert score["signals"] == 2
    assert sorted(score["signal_types"]) == ["funding", "hiring"]


def test_multi_signal_bonus_caps_at_0_3():
    """5 distinct types: 0.5 avg + min(0.5, 0.3) + min(0.25, 0.2) = 1.0 (hard cap)."""
    intel = DealIntelligence()
    for signal_type in ["hiring", "funding", "expansion", "tech_stack", "intent"]:
        intel.add_signal(_signal("Acme Analytics", signal_type, 0.5))

    score = intel.get_account_score("Acme Analytics")

    assert score["score"] == 1.0
    assert score["signals"] == 5
    assert score["recent_signals"] == 5
    assert len(score["signal_types"]) == 5


def test_recency_bonus_caps_at_0_2():
    """5 recent signals of one type: 0.5 + 0.1 + min(0.25, 0.2) = 0.8."""
    intel = DealIntelligence()
    for _ in range(5):
        intel.add_signal(_signal("Acme Analytics", "intent", 0.5))

    score = intel.get_account_score("Acme Analytics")

    assert score["score"] == 0.8
    assert score["recent_signals"] == 5
    assert score["signal_types"] == ["intent"]


def test_old_signals_get_no_recency_bonus():
    """Signals older than 30 days: 0.8 avg + 0.1 type bonus + 0 recency = 0.9."""
    intel = DealIntelligence()
    intel.add_signal(_signal("Acme Analytics", "hiring", 0.8, days_old=40))

    score = intel.get_account_score("Acme Analytics")

    assert score["score"] == 0.9
    assert score["recent_signals"] == 0


def test_recency_boundary_exactly_30_days_is_not_recent():
    intel = DealIntelligence()
    intel.add_signal(_signal("Acme Analytics", "hiring", 0.8, days_old=30))

    score = intel.get_account_score("Acme Analytics")

    assert score["recent_signals"] == 0
    assert score["score"] == 0.9


def test_recency_boundary_29_days_is_recent():
    intel = DealIntelligence()
    intel.add_signal(_signal("Acme Analytics", "hiring", 0.8, days_old=29))

    score = intel.get_account_score("Acme Analytics")

    assert score["recent_signals"] == 1
    assert score["score"] == 0.95


def test_score_never_exceeds_1():
    intel = DealIntelligence()
    for signal_type in ["hiring", "funding", "expansion"]:
        intel.add_signal(_signal("Acme Analytics", signal_type, 1.0))

    assert intel.get_account_score("Acme Analytics")["score"] == 1.0


def test_get_top_accounts_sorted_and_limited():
    intel = DealIntelligence()
    for signal_type in ["hiring", "funding", "expansion", "tech_stack", "intent"]:
        intel.add_signal(_signal("Acme Analytics", signal_type, 0.5))  # score 1.0
    intel.add_signal(_signal("Northwind Robotics", "hiring", 0.8))  # score 0.95
    intel.add_signal(_signal("Harborline Systems", "tech_stack", 0.4))  # score 0.55

    top = intel.get_top_accounts(limit=2)

    assert [acc["account"] for acc in top] == ["Acme Analytics", "Northwind Robotics"]
    assert [acc["score"] for acc in top] == [1.0, 0.95]
    assert len(top) == 2


def test_get_top_accounts_default_limit_and_excludes_unsignalled():
    intel = DealIntelligence()
    intel.add_signal(_signal("Northwind Robotics", "hiring", 0.8))

    top = intel.get_top_accounts()

    assert len(top) == 1
    assert top[0]["account"] == "Northwind Robotics"
    assert all(acc["account"] != "Acme Analytics" for acc in top)


def test_get_signals_by_type_filters():
    intel = DealIntelligence()
    intel.add_signal(_signal("Acme Analytics", "hiring", 0.8))
    intel.add_signal(_signal("Acme Analytics", "expansion", 0.9))
    intel.add_signal(_signal("Northwind Robotics", "hiring", 0.6))

    hiring = intel.get_signals_by_type("hiring")
    none = intel.get_signals_by_type("funding")

    assert len(hiring) == 2
    assert {s.account_name for s in hiring} == {"Acme Analytics", "Northwind Robotics"}
    assert none == []


def test_add_signal_accumulates_in_order():
    intel = DealIntelligence()
    first = _signal("Acme Analytics", "hiring", 0.8)
    second = _signal("Northwind Robotics", "tech_stack", 0.6)
    intel.add_signal(first)
    intel.add_signal(second)

    assert intel.signals == [first, second]
