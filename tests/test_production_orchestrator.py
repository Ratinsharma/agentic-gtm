"""Unit tests for orchestrator.production_orchestrator.

No network / no API keys: ModelRouter is replaced with a recording fake at
construction, all agents are in-process fakes, and asyncio.sleep is stubbed on
retry paths so the suite stays fast and deterministic.
"""
import asyncio
import json
import time

import pytest

import orchestrator.production_orchestrator as po
from orchestrator.production_orchestrator import (
    AgentContract,
    CircuitBreaker,
    CircuitState,
    ProductionOrchestrator,
)

# Phase key -> (contract/agent name, role used by _invoke)
_PHASE_META = {
    "scout": ("GitHub Scout", "scout"),
    "analyst": ("Pattern Analyst", "analyst"),
    "critic": ("Quality Critic", "critic"),
    "synthesizer": ("Synthesizer", "synthesizer"),
    "gtm": ("GTM Translator", "translator"),
    "evaluator": ("Evaluator", "evaluator"),
}

_PHASE_OUTPUTS = {
    "scout": {"findings": [{"title": "owner/repo"}], "confidence": 0.9},
    "analyst": {"insights": "patterns", "recommendations": ["do x"]},
    "critic": {"score": 4, "feedback": "solid"},
    "synthesizer": {"summary": "the plan", "key_points": ["a", "b"]},
    "gtm": {"strategy": "land", "tactics": ["outbound"]},
    "evaluator": {"grade": "APPROVED", "justification": "scores >= 4"},
}


class _FakeRouter:
    """Stand-in for ModelRouter: records config, exposes async close()."""

    instances = []

    def __init__(self, config):
        self.config = config
        self.closed = False
        _FakeRouter.instances.append(self)

    async def close(self):
        self.closed = True


def _build_orchestrator(monkeypatch, config_path=None):
    """Construct a ProductionOrchestrator whose router is the recording fake."""
    _FakeRouter.instances = []
    monkeypatch.setattr(po, "ModelRouter", _FakeRouter)
    orch = ProductionOrchestrator(config_path)
    return orch, _FakeRouter.instances


@pytest.fixture
def orch(monkeypatch):
    instance, routers = _build_orchestrator(monkeypatch)
    instance._routers = routers
    return instance


@pytest.fixture
def fast_sleep(monkeypatch):
    """Collapse retry backoff sleeps (2**attempt seconds) to a single yield."""
    real_sleep = asyncio.sleep

    async def _sleep(_delay, *args, **kwargs):
        await real_sleep(0)

    monkeypatch.setattr(asyncio, "sleep", _sleep)


class _PhaseAgent:
    """Async fake agent with a contract-matching name/role and canned output.

    If output is an Exception instance, run() raises it; if it is a dict with
    an "error" key it is returned as-is (the agent-level error payload).
    """

    def __init__(self, name, role, output, records=None, invocations=None):
        self.name = name
        self.role = role
        self._output = output
        self._records = records
        self._invocations = invocations

    async def run(self, *args, **kwargs):
        if self._invocations is not None:
            self._invocations.append((self.role, args, kwargs))
        if isinstance(self._output, Exception):
            raise self._output
        return self._output


def _install_phase_factory(monkeypatch, overrides=None, records=None, invocations=None):
    """Patch ProductionOrchestrator._create_agent to return per-phase fakes.

    `overrides` maps a phase key (e.g. "scout") to a replacement agent;
    phases without overrides get a success fake with that phase's canned output.
    """
    overrides = overrides or {}

    def factory(_self, name):
        if name in overrides:
            return overrides[name]
        agent_name, role = _PHASE_META[name]
        return _PhaseAgent(
            agent_name, role, _PHASE_OUTPUTS[name],
            records=records, invocations=invocations,
        )

    monkeypatch.setattr(po.ProductionOrchestrator, "_create_agent", factory)


def _failing(phase, exc):
    agent_name, role = _PHASE_META[phase]
    return _PhaseAgent(agent_name, role, exc)


# ─── CircuitBreaker ────────────────────────────────────────────────────────


def test_circuit_breaker_starts_closed_and_executes():
    cb = CircuitBreaker()
    assert cb.state is CircuitState.CLOSED
    assert cb.failure_count == 0
    assert cb.last_failure_time == 0.0
    assert cb.can_execute() is True


def test_circuit_opens_at_failure_threshold():
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=60.0)
    cb.record_failure()
    cb.record_failure()
    assert cb.state is CircuitState.CLOSED
    assert cb.can_execute() is True
    cb.record_failure()
    assert cb.state is CircuitState.OPEN
    assert cb.can_execute() is False


def test_circuit_open_stays_blocked_before_recovery_timeout():
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=60.0)
    cb.record_failure()
    assert cb.state is CircuitState.OPEN
    assert cb.can_execute() is False
    assert cb.state is CircuitState.OPEN  # no transition while blocked


def test_circuit_open_recovers_to_half_open_after_timeout():
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=0.01)
    cb.record_failure()
    cb.last_failure_time = time.time() - 1.0  # simulate recovery window elapsed
    assert cb.can_execute() is True
    assert cb.state is CircuitState.HALF_OPEN


def test_half_open_allows_execution():
    cb = CircuitBreaker()
    cb.state = CircuitState.HALF_OPEN
    assert cb.can_execute() is True


def test_record_success_closes_and_resets_failures():
    cb = CircuitBreaker(failure_threshold=2)
    cb.record_failure()
    cb.record_failure()
    assert cb.state is CircuitState.OPEN
    cb.record_success()
    assert cb.state is CircuitState.CLOSED
    assert cb.failure_count == 0


# ─── AgentContract ─────────────────────────────────────────────────────────


def test_contract_validate_input_requires_all_keys():
    contract = AgentContract(
        "X", {"required": ["a", "b"]}, {"required": ["y"]}, timeout=5.0
    )
    assert contract.validate_input({"a": 1, "b": 2}) is True
    assert contract.validate_input({"a": 1}) is False
    assert contract.validate_input({}) is False


def test_contract_validate_input_empty_schema_accepts_anything():
    contract = AgentContract("X", {}, {"required": []})
    assert contract.validate_input({}) is True


def test_contract_validate_output_requires_all_keys():
    contract = AgentContract("X", {"required": ["a"]}, {"required": ["y", "z"]})
    assert contract.validate_output({"y": 1, "z": 2}) is True
    assert contract.validate_output({"y": 1}) is False


def test_contract_defaults_and_fields():
    contract = AgentContract("Agent", {"required": ["q"]}, {"required": ["r"]})
    assert contract.name == "Agent"
    assert contract.timeout == 60.0
    assert contract.input_schema == {"required": ["q"]}
    assert contract.output_schema == {"required": ["r"]}


# ─── Construction / config ─────────────────────────────────────────────────


def test_construction_registers_six_contracts_with_expected_timeouts(orch):
    expected = {
        "GitHub Scout": (["query", "sources"], 45.0),
        "Pattern Analyst": (["data", "framework"], 60.0),
        "Quality Critic": (["analysis", "criteria"], 30.0),
        "Synthesizer": (["analyses", "target_audience"], 45.0),
        "GTM Translator": (["synthesis", "market"], 60.0),
        "Evaluator": (["output", "rubric"], 30.0),
    }
    assert set(orch.contracts) == set(expected)
    for name, (required, timeout) in expected.items():
        contract = orch.contracts[name]
        assert contract.name == name
        assert contract.timeout == timeout
        assert contract.input_schema["required"] == required
        assert "required" in contract.output_schema


def test_construction_initial_metrics(orch):
    assert orch.metrics == {
        "total_runs": 0,
        "successful_runs": 0,
        "failed_runs": 0,
        "total_tokens": 0,
        "total_cost": 0.0,
    }
    assert orch.circuit_breakers == {}


def test_construction_wires_fake_router_with_loaded_config(orch):
    assert len(orch._routers) == 1
    config = orch._routers[0].config
    assert "models" in config
    assert "routing" in config
    assert "retry" in config


def test_construction_with_config_path_merges_yaml(monkeypatch, tmp_path):
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text(
        "retry:\n  max_retries: 1\noutput_dir: custom/out\n", encoding="utf-8"
    )
    orch, routers = _build_orchestrator(monkeypatch, config_path=str(cfg))
    config = routers[0].config
    assert config["retry"] == {"max_retries": 1}
    assert config["output_dir"] == "custom/out"
    assert "models" in config  # defaults retained
    assert orch.metrics["total_runs"] == 0


def test_get_circuit_breaker_is_cached_per_agent(orch):
    cb1 = orch.get_circuit_breaker("GitHub Scout")
    cb2 = orch.get_circuit_breaker("GitHub Scout")
    other = orch.get_circuit_breaker("Evaluator")
    assert cb1 is cb2
    assert other is not cb1
    assert set(orch.circuit_breakers) == {"GitHub Scout", "Evaluator"}


# ─── _invoke role dispatch ─────────────────────────────────────────────────


class _RecorderAgent:
    def __init__(self, role):
        self.role = role
        self.name = "Recorder"
        self.calls = []

    async def run(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return {"ok": True}


@pytest.mark.parametrize(
    "role,input_data,expected_args",
    [
        (
            "scout",
            {"query": "EU AI", "sources": ["github"]},
            (json.dumps({"query": "EU AI", "sources": ["github"]}),),
        ),
        (
            "analyst",
            {"data": {"findings": []}, "framework": "porter_five_forces"},
            ({"findings": []}, "porter_five_forces"),
        ),
        (
            "critic",
            {"scouts": [{"t": 1}], "analysis": {"i": 2}, "criteria": ["accuracy"]},
            ([{"t": 1}], {"i": 2}, json.dumps(["accuracy"])),
        ),
        (
            "synthesizer",
            {
                "scouts": [{"t": 1}],
                "analyses": [{"i": 2}],
                "critics": [{"s": 3}],
                "target_audience": "GTM",
            },
            ([{"t": 1}], [{"i": 2}], [{"s": 3}], json.dumps("GTM")),
        ),
        (
            "translator",
            {"synthesis": {"summary": "x"}, "market": "Ireland"},
            ({"summary": "x"}, "Ireland"),
        ),
        (
            "evaluator",
            {"output": {"strategy": "y"}, "rubric": ["clarity"]},
            ({"strategy": "y"}, json.dumps(["clarity"])),
        ),
        ("unknown_role", {"k": "v"}, ({"k": "v"},)),
    ],
)
def test_invoke_dispatches_by_role(orch, role, input_data, expected_args):
    agent = _RecorderAgent(role)

    async def _run():
        coro = orch._invoke(agent, input_data)
        return await coro

    result = asyncio.run(_run())
    assert result == {"ok": True}
    assert agent.calls == [(expected_args, {})]


# ─── execute_agent ─────────────────────────────────────────────────────────


def test_execute_agent_success_returns_data_cost_tokens(orch):
    agent = _PhaseAgent(
        "GitHub Scout", "scout", {"findings": [], "cost": 0.25, "tokens": 100}
    )

    async def _run():
        return await orch.execute_agent(agent, {"query": "q", "sources": ["github"]})

    result = asyncio.run(_run())
    assert result.success is True
    assert result.error is None
    assert result.data == {"findings": [], "cost": 0.25, "tokens": 100}
    assert result.cost == 0.25
    assert result.tokens == 100
    assert orch.metrics["successful_runs"] == 1
    assert orch.metrics["failed_runs"] == 0
    assert orch.get_circuit_breaker("GitHub Scout").state is CircuitState.CLOSED


def test_execute_agent_invalid_input_short_circuits(orch):
    agent = _PhaseAgent("GitHub Scout", "scout", {"findings": []})

    async def _run():
        return await orch.execute_agent(agent, {"query": "missing sources key"})

    result = asyncio.run(_run())
    assert result.success is False
    assert result.error == "Invalid input for GitHub Scout"
    assert orch.metrics == {
        "total_runs": 0,
        "successful_runs": 0,
        "failed_runs": 0,
        "total_tokens": 0,
        "total_cost": 0.0,
    }
    assert orch.circuit_breakers == {}


def test_execute_agent_open_circuit_short_circuits(orch):
    cb = orch.get_circuit_breaker("GitHub Scout")
    cb.state = CircuitState.OPEN
    cb.last_failure_time = time.time()
    agent = _PhaseAgent("GitHub Scout", "scout", {"findings": []})

    async def _run():
        return await orch.execute_agent(agent, {"query": "q", "sources": ["github"]})

    result = asyncio.run(_run())
    assert result.success is False
    assert result.error == "Circuit breaker open for GitHub Scout"


def test_execute_agent_error_dict_exhausts_retries(orch, fast_sleep):
    agent = _PhaseAgent(
        "Quality Critic",
        "critic",
        {"error": "model said no"},
    )

    async def _run():
        return await orch.execute_agent(
            agent,
            {"scouts": [], "analysis": {"i": 1}, "criteria": ["accuracy"]},
        )

    result = asyncio.run(_run())
    assert result.success is False
    assert result.error == "model said no"
    assert orch.metrics["failed_runs"] == 1
    # three recorded failures trip the default threshold of 3
    cb = orch.get_circuit_breaker("Quality Critic")
    assert cb.failure_count == 3
    assert cb.state is CircuitState.OPEN


def test_execute_agent_error_dict_recovers_before_last_attempt(orch, fast_sleep):
    agent = _PhaseAgent("GitHub Scout", "scout", None)
    flaky_outputs = [{"error": "transient"}, {"findings": [], "tokens": 7}]

    async def flaky_run(*args, **kwargs):
        return flaky_outputs.pop(0)

    agent.run = flaky_run

    async def _run():
        return await orch.execute_agent(agent, {"query": "q", "sources": ["github"]})

    result = asyncio.run(_run())
    assert result.success is True
    assert result.data == {"findings": [], "tokens": 7}
    assert result.tokens == 7
    assert orch.metrics["successful_runs"] == 1
    assert orch.metrics["failed_runs"] == 0
    # one recorded failure, then success resets the breaker
    cb = orch.get_circuit_breaker("GitHub Scout")
    assert cb.state is CircuitState.CLOSED
    assert cb.failure_count == 0


def test_execute_agent_timeout_returns_after_retries(orch):
    orch.contracts["GitHub Scout"].timeout = 0.01

    agent = _PhaseAgent("GitHub Scout", "scout", {"findings": []})

    async def slow_run(*args, **kwargs):
        await asyncio.sleep(10)  # cancelled by wait_for long before completion
        return {"findings": []}

    agent.run = slow_run

    async def _run():
        return await orch.execute_agent(agent, {"query": "q", "sources": ["github"]})

    result = asyncio.run(_run())
    assert result.success is False
    assert result.error == "Timeout after 3 retries"
    assert orch.metrics["failed_runs"] == 1
    cb = orch.get_circuit_breaker("GitHub Scout")
    assert cb.state is CircuitState.OPEN


def test_execute_agent_exception_exhausts_retries(orch, fast_sleep):
    agent = _PhaseAgent("Pattern Analyst", "analyst", RuntimeError("boom"))

    async def _run():
        return await orch.execute_agent(
            agent, {"data": [{"t": 1}], "framework": "porter_five_forces"}
        )

    result = asyncio.run(_run())
    assert result.success is False
    assert result.error == "boom"
    assert orch.metrics["successful_runs"] == 0
    assert orch.metrics["failed_runs"] == 1
    assert orch.get_circuit_breaker("Pattern Analyst").state is CircuitState.OPEN


def test_execute_agent_non_dict_result_yields_zero_cost_tokens(orch):
    agent = _PhaseAgent("GitHub Scout", "scout", "plain text payload")

    async def _run():
        return await orch.execute_agent(agent, {"query": "q", "sources": ["github"]})

    result = asyncio.run(_run())
    assert result.success is True
    assert result.data == "plain text payload"
    assert result.cost == 0.0
    assert result.tokens == 0


def test_execute_agent_without_contract_skips_validation(orch):
    # name is not registered in self.contracts -> no input validation, default timeout
    agent = _PhaseAgent("Mystery Agent", "custom_role", {"anything": True})

    async def _run():
        return await orch.execute_agent(agent, {"no": "required keys"})

    result = asyncio.run(_run())
    assert result.success is True
    assert result.data == {"anything": True}


# ─── run_swarm pipeline ────────────────────────────────────────────────────


def test_run_swarm_happy_path_assembles_all_phases(monkeypatch, orch):
    invocations = []
    _install_phase_factory(monkeypatch, invocations=invocations)

    result = asyncio.run(orch.run_swarm("EU AI Act tools", market="Germany"))

    assert result["query"] == "EU AI Act tools"
    assert result["market"] == "Germany"
    assert result["elapsed_seconds"] >= 0
    assert result["scout"] == _PHASE_OUTPUTS["scout"]
    assert result["analyst"] == _PHASE_OUTPUTS["analyst"]
    assert result["critic"] == _PHASE_OUTPUTS["critic"]
    assert result["synthesizer"] == _PHASE_OUTPUTS["synthesizer"]
    assert result["gtm"] == _PHASE_OUTPUTS["gtm"]
    assert result["evaluator"] == _PHASE_OUTPUTS["evaluator"]
    assert "error" not in result

    metrics = result["metrics"]
    assert metrics["total_runs"] == 1
    assert metrics["successful_runs"] == 6
    assert metrics["failed_runs"] == 0

    # metrics in the result are a snapshot copy, not a live reference
    result["metrics"]["total_runs"] = 999
    assert orch.metrics["total_runs"] == 1

    # phase input assembly, verified through each role's _invoke mapping
    by_role = {}
    for role, args, _kwargs in invocations:
        by_role.setdefault(role, []).append(args)
    assert set(by_role) == set(_PHASE_META[k][1] for k in _PHASE_META)

    scout_args = by_role["scout"][0]
    scout_input = json.loads(scout_args[0])
    assert scout_input["query"] == "EU AI Act tools"
    assert scout_input["sources"] == ["github", "arxiv", "producthunt", "blogs"]

    assert by_role["analyst"][0][1] == "porter_five_forces"
    assert json.loads(by_role["critic"][0][2]) == [
        "accuracy", "completeness", "actionability",
    ]
    assert json.loads(by_role["synthesizer"][0][3]) == "GTM"
    assert len(by_role["synthesizer"][0][1]) == 2  # analyst + critic analyses
    assert by_role["translator"][0][1] == "Germany"
    assert json.loads(by_role["evaluator"][0][1]) == [
        "clarity", "specificity", "actionability", "market_fit",
    ]


def test_run_swarm_defaults_market_to_ireland(monkeypatch, orch):
    invocations = []
    _install_phase_factory(monkeypatch, invocations=invocations)

    result = asyncio.run(orch.run_swarm("query only"))
    assert result["market"] == "Ireland"
    translator_calls = [c for c in invocations if c[0] == "translator"]
    assert translator_calls[0][1][1] == "Ireland"


@pytest.mark.parametrize(
    "phase,error_prefix",
    [
        ("scout", "Scout failed"),
        ("analyst", "Analyst failed"),
        ("critic", "Critic failed"),
        ("synthesizer", "Synthesizer failed"),
        ("gtm", "GTM failed"),
    ],
)
def test_run_swarm_phase_failure_returns_structured_error(
    monkeypatch, orch, fast_sleep, phase, error_prefix
):
    _install_phase_factory(
        monkeypatch, overrides={phase: _failing(phase, RuntimeError("phase down"))}
    )

    result = asyncio.run(orch.run_swarm("EU AI Act tools"))

    assert result == {"error": f"{error_prefix}: phase down"}
    assert orch.metrics["total_runs"] == 1
    assert orch.metrics["failed_runs"] == 1
    # the failing phase's breaker recorded 3 failures and opened
    agent_name = _PHASE_META[phase][0]
    assert orch.get_circuit_breaker(agent_name).state is CircuitState.OPEN


def test_run_swarm_error_payload_from_phase_surfaces_in_error(monkeypatch, orch, fast_sleep):
    _install_phase_factory(
        monkeypatch,
        overrides={"scout": _failing("scout", {"error": "upstream 503"})},
    )

    result = asyncio.run(orch.run_swarm("q"))
    assert result == {"error": "Scout failed: upstream 503"}


def test_run_swarm_open_scout_circuit_skips_agent_call(monkeypatch, orch):
    invocations = []
    _install_phase_factory(monkeypatch, invocations=invocations)
    cb = orch.get_circuit_breaker("GitHub Scout")
    cb.state = CircuitState.OPEN
    cb.last_failure_time = time.time()

    result = asyncio.run(orch.run_swarm("q"))

    assert result == {"error": "Scout failed: Circuit breaker open for GitHub Scout"}
    assert invocations == []


def test_run_swarm_evaluator_failure_surfaces_error(monkeypatch, orch, fast_sleep):
    """Evaluator failures are surfaced like every other phase — not swallowed."""
    _install_phase_factory(
        monkeypatch,
        overrides={"evaluator": _failing("evaluator", RuntimeError("eval down"))},
    )

    result = asyncio.run(orch.run_swarm("q"))

    assert result == {"error": "Evaluator failed: eval down"}
    assert orch.metrics["failed_runs"] == 1


# ─── _create_agent ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "phase,expected_class,expected_name,expected_role",
    [
        ("scout", "GitHubScout", "GitHub Scout", "scout"),
        ("analyst", "PatternAnalyst", "Pattern Analyst", "analyst"),
        ("critic", "QualityCritic", "Quality Critic", "critic"),
        ("synthesizer", "Synthesizer", "Synthesizer", "synthesizer"),
        ("gtm", "GTMTranslator", "GTM Translator", "translator"),
        ("evaluator", "Evaluator", "Evaluator", "evaluator"),
        ("unknown-phase", "GitHubScout", "GitHub Scout", "scout"),
    ],
)
def test_create_agent_builds_expected_agent(
    orch, phase, expected_class, expected_name, expected_role
):
    agent = orch._create_agent(phase)
    assert type(agent).__name__ == expected_class
    assert agent.name == expected_name
    assert agent.role == expected_role
    assert agent.model_router is orch.router


# ─── close() ───────────────────────────────────────────────────────────────


def test_close_closes_router(orch):
    router = orch._routers[0]
    asyncio.run(orch.close())
    assert router.closed is True


def test_close_is_noop_without_router(monkeypatch):
    orch, _ = _build_orchestrator(monkeypatch)
    del orch.router
    asyncio.run(orch.close())  # must not raise


def test_close_is_noop_when_router_has_no_close(monkeypatch):
    orch, _ = _build_orchestrator(monkeypatch)
    orch.router = object()  # no .close attribute
    asyncio.run(orch.close())  # must not raise


def test_close_skips_non_callable_close(monkeypatch):
    orch, _ = _build_orchestrator(monkeypatch)
    orch.router = type("R", (), {"close": None})()
    asyncio.run(orch.close())  # must not raise


# ─── module main() ─────────────────────────────────────────────────────────


def test_main_runs_sample_swarm_and_prints_json(monkeypatch, capsys):
    captured = {}

    class _FakeOrchestrator:
        def __init__(self, config_path=None):
            captured["config_path"] = config_path

        async def run_swarm(self, query, market="Ireland"):
            captured["query"] = query
            captured["market"] = market
            return {"query": query, "market": market, "ok": True}

    monkeypatch.setattr(po, "ProductionOrchestrator", _FakeOrchestrator)

    result = asyncio.run(po.main())

    assert result == {
        "query": "EU AI Act compliance tools for Irish enterprises",
        "market": "Ireland",
        "ok": True,
    }
    assert captured["query"] == "EU AI Act compliance tools for Irish enterprises"
    assert captured["market"] == "Ireland"
    printed = json.loads(capsys.readouterr().out)
    assert printed == result
