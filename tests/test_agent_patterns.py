"""Runnable single/multi agent pattern workflows must work with a fake router.

These workflow functions construct ModelRouter(load_config()) internally, so the
tests monkeypatch ModelRouter in each workflow module's namespace with a fake
that records calls — no network, no API keys. This documents the routing tiers
(mid / cheap / strong) and the shape of each pattern's result.
"""
import asyncio

import examples.generative_baseline as baseline
import orchestrator.workflows.multi_agent_patterns as multi
import orchestrator.workflows.single_agent_patterns as single
from examples.generative_baseline import objection_handler
from orchestrator.workflows.multi_agent_patterns import parallel_research
from orchestrator.workflows.single_agent_patterns import meddicc_qualification, research_summarize


def _install_fake_router(monkeypatch, module):
    """Replace ModelRouter in `module` with a recording fake; return its instances."""
    instances = []

    class FakeRouter:
        def __init__(self, config):
            self.config = config
            self.calls = []
            self.closed = False
            instances.append(self)

        async def call(self, model_tier, system, user, max_tokens=4096, temperature=0.3):
            self.calls.append(
                {"tier": model_tier, "system": system, "user": user, "max_tokens": max_tokens}
            )
            return {"text": f"echo:{user}", "cost": 0.0, "tokens": 0}

        async def close(self):
            self.closed = True

    monkeypatch.setattr(module, "ModelRouter", FakeRouter)
    return instances


def test_research_summarize_uses_mid_tier(monkeypatch):
    routers = _install_fake_router(monkeypatch, single)

    async def _run():
        return await research_summarize("EU AI Act")

    result = asyncio.run(_run())

    assert result == {"query": "EU AI Act", "summary": "echo:Research: EU AI Act"}
    assert len(routers) == 1
    router = routers[0]
    assert len(router.calls) == 1
    call = router.calls[0]
    assert call["tier"] == "mid"
    assert call["max_tokens"] == 2048
    assert call["user"] == "Research: EU AI Act"
    assert "research analyst" in call["system"]
    assert router.closed is True


def test_meddicc_qualification_uses_mid_tier(monkeypatch):
    routers = _install_fake_router(monkeypatch, single)

    async def _run():
        return await meddicc_qualification("Acme Corp", "Pilot stalled at procurement")

    result = asyncio.run(_run())

    assert result["company"] == "Acme Corp"
    assert result["meddpicc"] == "echo:Company: Acme Corp\nNotes: Pilot stalled at procurement"
    assert len(routers) == 1
    call = routers[0].calls[0]
    assert call["tier"] == "mid"
    assert call["max_tokens"] == 4096
    assert "MEDDPICC" in call["system"]
    assert routers[0].closed is True


def test_parallel_research_preserves_order_with_cheap_tier(monkeypatch):
    routers = _install_fake_router(monkeypatch, multi)
    queries = ["market size", "competitors", "hiring"]

    async def _run():
        return await parallel_research(queries)

    result = asyncio.run(_run())

    assert result == [
        {"query": "market size", "result": "echo:market size"},
        {"query": "competitors", "result": "echo:competitors"},
        {"query": "hiring", "result": "echo:hiring"},
    ]
    assert len(routers) == 1
    router = routers[0]
    assert len(router.calls) == 3
    assert all(c["tier"] == "cheap" for c in router.calls)
    assert all(c["max_tokens"] == 1024 for c in router.calls)
    assert [c["user"] for c in router.calls] == queries
    assert "concise" in router.calls[0]["system"]
    assert router.closed is True


def test_parallel_research_empty_queries(monkeypatch):
    _install_fake_router(monkeypatch, multi)

    async def _run():
        return await parallel_research([])

    assert asyncio.run(_run()) == []


def test_objection_handler_uses_strong_tier(monkeypatch):
    routers = _install_fake_router(monkeypatch, baseline)

    async def _run():
        return await objection_handler("Acme Corp", "too expensive")

    result = asyncio.run(_run())

    assert result == {
        "company": "Acme Corp",
        "objection": "too expensive",
        "response": "echo:Company: Acme Corp\nObjection: too expensive",
    }
    assert len(routers) == 1
    call = routers[0].calls[0]
    assert call["tier"] == "strong"
    assert call["max_tokens"] == 4096
    assert "objection handler" in call["system"]
    assert routers[0].closed is True


def test_workflows_receive_default_config_shape(monkeypatch):
    """ModelRouter(load_config()) is fed the DEFAULT_CONFIG keys, not a file load."""
    routers = _install_fake_router(monkeypatch, single)

    async def _run():
        await research_summarize("anything")

    asyncio.run(_run())

    config = routers[0].config
    assert "models" in config
    assert "routing" in config
    assert "retry" in config
