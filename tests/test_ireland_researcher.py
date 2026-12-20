"""Ireland GTM demo agents — SIMULATED fixtures, no live research or API calls.

IrelandGTMResearcher and IrelandAEOutbound sleep briefly (asyncio.sleep) and
return hardcoded fixture data; neither touches the model router. Constructors
follow the BaseAgent(model_router, name, role) super() contract. These tests
pin the fixture structure and exact fixture values, and a router stub that
fails on any attribute access proves run() never calls the model.
"""
import asyncio
from datetime import datetime

import orchestrator.ireland_researcher as ireland_researcher
from orchestrator.agents import BaseAgent
from orchestrator.ireland_researcher import IrelandAEOutbound, IrelandGTMResearcher


class _StubRouter:
    """Duck-typed ModelRouter stand-in; any attribute access fails loudly."""

    def __getattr__(self, item):
        raise AssertionError(
            f"simulated agent must not touch the router (attempted {item!r})"
        )


def test_module_docstring_marks_simulated():
    assert "SIMULATED" in ireland_researcher.__doc__
    assert "fixture" in ireland_researcher.__doc__.lower()
    assert "IrelandGTMResearcher" in ireland_researcher.__doc__
    assert "IrelandAEOutbound" in ireland_researcher.__doc__


def test_researcher_constructs_with_single_router_arg():
    agent = IrelandGTMResearcher(_StubRouter())

    assert isinstance(agent, BaseAgent)
    assert agent.name == "Ireland GTM Researcher"
    assert agent.role == "researcher"
    assert isinstance(agent.model_router, _StubRouter)
    assert agent.ireland_market["country"] == "Ireland"


def test_researcher_run_returns_fixture_structure_and_values():
    agent = IrelandGTMResearcher(_StubRouter())

    result = asyncio.run(agent.run({}))

    assert set(result) == {"query", "market", "findings", "confidence", "timestamp"}
    assert result["query"] == "AI compliance tools market"  # default query
    assert result["confidence"] == 0.85
    datetime.fromisoformat(result["timestamp"])  # parseable ISO timestamp

    market = result["market"]
    assert market["country"] == "Ireland"
    assert market["region"] == "EMEA"
    assert market["currency"] == "EUR"
    assert market["language"] == "English"
    assert market["tech_hub"] == "Dublin"
    assert market["competent_authorities"] == 15
    assert market["regulatory_framework"] == "EU AI Act"
    assert "Northwind Robotics" in market["major_tech_companies"]
    assert "Acme Analytics" in market["major_tech_companies"]
    assert "Fieldstone Labs" in market["ai_startups"]

    findings = result["findings"]
    assert findings["market_size"] == "€2.1B AI market in Ireland (2026)"
    assert findings["growth_rate"] == "23% YoY"
    assert "FinTech" in findings["key_verticals"]
    assert "Enterprise SaaS" in findings["key_verticals"]
    assert "EU AI Act" in findings["compliance_demand"]


def test_researcher_run_passes_query_through():
    agent = IrelandGTMResearcher(_StubRouter())

    result = asyncio.run(agent.run({"query": "AI governance tools"}))

    assert result["query"] == "AI governance tools"
    assert result["confidence"] == 0.85


def test_outbound_constructs_with_single_router_arg():
    agent = IrelandAEOutbound(_StubRouter())

    assert isinstance(agent, BaseAgent)
    assert agent.name == "Ireland AE Outbound"
    assert agent.role == "outbound"


def test_outbound_run_returns_canned_sequence_with_defaults():
    agent = IrelandAEOutbound(_StubRouter())

    result = asyncio.run(agent.run({}))

    assert set(result) == {"account", "persona", "sequence", "confidence"}
    assert result["account"] == {}
    assert result["persona"] == "CTO"  # default persona
    assert result["confidence"] == 0.78

    sequence = result["sequence"]
    assert len(sequence) == 6
    assert [step["day"] for step in sequence] == [1, 3, 5, 7, 10, 14]
    assert {step["channel"] for step in sequence} == {"email", "linkedin", "phone"}
    assert sequence[0]["channel"] == "email"
    assert sequence[0]["type"] == "personalized_intro"
    assert sequence[1]["type"] == "connection_request"
    assert sequence[3]["channel"] == "phone"
    assert sequence[-1]["type"] == "breakup"
    assert all(set(step) == {"day", "channel", "type"} for step in sequence)


def test_outbound_run_passes_account_and_persona_through():
    agent = IrelandAEOutbound(_StubRouter())
    account = {"name": "Acme Analytics", "domain": "acme-analytics.example"}

    result = asyncio.run(agent.run({"account": account, "persona": "VP Engineering"}))

    assert result["account"] == account
    assert result["persona"] == "VP Engineering"
    assert len(result["sequence"]) == 6
