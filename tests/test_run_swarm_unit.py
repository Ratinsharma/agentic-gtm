"""Unit tests for orchestrator.run_swarm: run-dir naming, CLI help, failure path.

All agent classes are monkeypatched to in-process fakes, so no network calls
are made and the full pipeline (including artifact writing) runs in tmp_path.
"""
import asyncio
import json
import re
import sys

import pytest

import orchestrator.run_swarm as rs

RUN_DIR_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})-(?P<uuid>[0-9a-f]{8})-(?P<slug>.+)$"
)

WAVE_FILES = [
    "wave1_scouts.json",
    "wave2_analysts.json",
    "wave3_critics.json",
    "wave4_synthesis.json",
    "wave5_gtm_translation.json",
    "wave6_evaluation.json",
    "full_output.json",
]

ALL_AGENT_ATTRS = [
    "GitHubScout",
    "arXivScout",
    "ProductHuntScout",
    "BlogScout",
    "PatternAnalyst",
    "GapAnalyst",
    "QualityCritic",
    "CommercialCritic",
    "Synthesizer",
    "GTMTranslator",
    "Evaluator",
]


class _FakeAgent:
    name = "fake"

    def __init__(self, model_router=None):
        self.model_router = model_router

    async def run(self, *args, **kwargs):
        return {"agent": self.name, "ok": True}


class _FailingAgent(_FakeAgent):
    name = "GitHubScout"

    async def run(self, *args, **kwargs):
        raise RuntimeError("scout network down")


_RICH_GTM_FINDINGS = """# Sales Playbook

| Stage | Action | Owner | Metric |
| --- | --- | --- | --- |
| Prospect | Target 150 ICP accounts | SDR team | 30% reply rate |
| Demo | Run tailored product demos | AE team | 12 demos per month |
| Pilot | Deploy 2-week pilot programs | CS team | 6 pilots per quarter |
| Close | Implement procurement path | AE team | 45-day cycle |

## ICP Definition

Primary ICP: compliance teams at Series B fintech companies with 50-200 employees [1].
Secondary ICP: regulated AI vendors preparing EU AI Act conformity assessments [2].

## Value Proposition

- Cut audit preparation time by 40% based on 2025 pilot data
- Deploy in under 14 days with zero production downtime
- Track evidence collection through 1 unified dashboard

## Objection Handling

1. "Too expensive" -> ROI framework shows 6-month payback at 120k annual savings
2. "Security risk" -> SOC 2 Type II attestation and EU AI Act alignment
3. "Integration burden" -> 20+ native connectors, source: G2 reviews (2025)

## Competitive Positioning

Versus LegacyCorp: 3x faster deployment. Versus PointTool: 2x broader coverage.

## ROI Framework

120,000 annual savings per account; payback within 6 months; 5-year NPV positive.

## Content Angles

- Next steps: launch a quarterly benchmark webinar series
- Publish the 2026 EU AI Act readiness report
- Start a compliance-leader interview series

## MEDDICC Integration

Metrics: 40% time savings. Decision criteria: compliance certification.

Disclaimer: projections are based on pilot data; actual results may vary.
"""


class _RichGTMTranslator(_FakeAgent):
    name = "GTMTranslator"

    async def run(self, *args, **kwargs):
        return {"agent": self.name, "ok": True, "findings": _RICH_GTM_FINDINGS}


_MID_GTM_FINDINGS = """# GTM Summary

## ICP Definition

Compliance teams at mid-market fintech companies evaluating automation platforms for audit prep.

## Value Proposition

Our solution reduces manual evidence collection and deploys alongside existing audit tooling.

## Sales Playbook

- Target accounts in regulated fintech verticals
- Run tailored demos with compliance leads
- Track pilot adoption through weekly checkpoints

## ROI Framework

Pilot data shows meaningful savings per account within months.
"""


class _MidGTMTranslator(_FakeAgent):
    name = "GTMTranslator"

    async def run(self, *args, **kwargs):
        return {"agent": self.name, "ok": True, "findings": _MID_GTM_FINDINGS}


@pytest.fixture
def fake_agents(monkeypatch):
    for attr in ALL_AGENT_ATTRS:
        monkeypatch.setattr(rs, attr, _FakeAgent)
    monkeypatch.setattr(rs, "GTMTranslator", _RichGTMTranslator)


def _run_dirs(output_path):
    return [p for p in output_path.iterdir() if p.is_dir()]


def _run_pipeline(prompt, output_path):
    return asyncio.run(rs._run_pipeline(object(), prompt, str(output_path)))


def test_run_dir_matches_naming_convention(fake_agents, tmp_path):
    _run_pipeline("EU AI Act tools", tmp_path)
    dirs = _run_dirs(tmp_path)
    assert len(dirs) == 1
    match = RUN_DIR_RE.match(dirs[0].name)
    assert match is not None, dirs[0].name
    assert match.group("slug") == "EU-AI-Act-tools"
    assert match.group("uuid") != ""


def test_run_dir_unique_across_runs(fake_agents, tmp_path):
    for _ in range(2):
        _run_pipeline("EU AI Act tools", tmp_path)
    dirs = _run_dirs(tmp_path)
    assert len(dirs) == 2
    names = {d.name for d in dirs}
    assert len(names) == 2
    uuids = set()
    for name in names:
        match = RUN_DIR_RE.match(name)
        assert match is not None, name
        uuids.add(match.group("uuid"))
    assert len(uuids) == 2


def test_prompt_slug_truncated_to_50_chars(fake_agents, tmp_path):
    prompt = "enterprise compliance software market research deep dive extra words here"
    assert len(prompt) > 50
    _run_pipeline(prompt, tmp_path)
    dirs = _run_dirs(tmp_path)
    assert len(dirs) == 1
    match = RUN_DIR_RE.match(dirs[0].name)
    assert match is not None
    slug = match.group("slug")
    assert slug == prompt[:50].replace(" ", "-")
    assert len(slug) <= 50
    assert " " not in slug


def test_pipeline_writes_wave_artifacts(fake_agents, tmp_path):
    _run_pipeline("EU AI Act tools", tmp_path)
    dirs = _run_dirs(tmp_path)
    assert len(dirs) == 1
    run_dir = dirs[0]
    for name in WAVE_FILES:
        path = run_dir / name
        assert path.is_file(), name
        json.loads(path.read_text(encoding="utf-8"))
    wave1 = json.loads((run_dir / "wave1_scouts.json").read_text(encoding="utf-8"))
    assert len(wave1) == 4


def test_full_output_structure(fake_agents, tmp_path):
    prompt = "EU AI Act tools"
    result = _run_pipeline(prompt, tmp_path)
    assert set(result) == {
        "timestamp",
        "run_id",
        "prompt",
        "scouts",
        "analysts",
        "critics",
        "synthesis",
        "gtm_translation",
        "evaluation",
    }
    assert result["prompt"] == prompt
    assert len(result["scouts"]) == 4
    assert len(result["analysts"]) == 2
    assert len(result["critics"]) == 2
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}-[0-9a-f]{8}", result["run_id"])
    run_dirs = _run_dirs(tmp_path)
    assert run_dirs[0].name.startswith(f"{result['run_id']}-")


def test_scout_failure_exits_nonzero_with_partial_results(
    fake_agents, monkeypatch, tmp_path, capsys
):
    monkeypatch.setattr(rs, "GitHubScout", _FailingAgent)
    with pytest.raises(SystemExit) as excinfo:
        _run_pipeline("EU AI Act tools", tmp_path)
    assert excinfo.value.code == 1

    dirs = _run_dirs(tmp_path)
    assert len(dirs) == 1
    run_dir = dirs[0]
    wave1 = json.loads((run_dir / "wave1_scouts.json").read_text(encoding="utf-8"))
    assert wave1[0] == {"agent": "GitHubScout", "error": "scout network down"}
    full = json.loads((run_dir / "full_output.json").read_text(encoding="utf-8"))
    assert full["prompt"] == "EU AI Act tools"
    assert full["scouts"][0]["error"] == "scout network down"

    captured = capsys.readouterr()
    assert "Swarm failed with 1 agent error" in captured.err
    assert "Partial results saved" in captured.err


def test_quality_gate_reject_exits_2_with_provenance(
    fake_agents, monkeypatch, tmp_path, capsys
):
    monkeypatch.setattr(rs, "GTMTranslator", _FakeAgent)
    with pytest.raises(SystemExit) as excinfo:
        _run_pipeline("EU AI Act tools", tmp_path)
    assert excinfo.value.code == 2

    dirs = _run_dirs(tmp_path)
    assert len(dirs) == 1
    run_dir = dirs[0]
    eval_json = json.loads((run_dir / "wave6_evaluation.json").read_text(encoding="utf-8"))
    assert eval_json["verdict"] == "REJECT"
    assert eval_json["scores"]["completeness"] < 4.0
    full = json.loads((run_dir / "full_output.json").read_text(encoding="utf-8"))
    assert full["evaluation"]["verdict"] == "REJECT"

    captured = capsys.readouterr()
    assert "Quality gate REJECTED" in captured.err
    assert "Evaluation saved for provenance" in captured.err


def test_quality_gate_return_warns_and_exits_zero(
    fake_agents, monkeypatch, tmp_path, capsys
):
    monkeypatch.setattr(rs, "GTMTranslator", _MidGTMTranslator)
    result = _run_pipeline("EU AI Act tools", tmp_path)

    assert result["evaluation"]["verdict"] == "RETURN"
    captured = capsys.readouterr()
    assert "Quality gate RETURNED" in captured.out
    assert "Swarm complete" in captured.out


def test_quality_gate_approved_proceeds(fake_agents, tmp_path, capsys):
    result = _run_pipeline("EU AI Act tools", tmp_path)

    assert result["evaluation"]["verdict"] == "APPROVED"
    captured = capsys.readouterr()
    assert "Swarm complete" in captured.out
    assert "Quality gate RETURNED" not in captured.out


def test_main_help_exits_zero(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["agentic-gtm-swarm", "--help"])
    with pytest.raises(SystemExit) as excinfo:
        rs.main()
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    assert "usage:" in out
    assert "--output" in out
    assert "--config" in out


def test_run_swarm_closes_model_router(monkeypatch):
    created = []

    class _FakeRouter:
        def __init__(self, config):
            self.closed = False
            created.append(self)

        async def close(self):
            self.closed = True

    async def _fake_pipeline(model_router, research_prompt, output_dir):
        return {"ok": True}

    monkeypatch.setattr(rs, "ModelRouter", _FakeRouter)
    monkeypatch.setattr(rs, "_run_pipeline", _fake_pipeline)

    result = asyncio.run(rs.run_swarm("prompt", "unused-dir"))
    assert result == {"ok": True}
    assert len(created) == 1
    assert created[0].closed is True


def test_run_swarm_closes_model_router_on_failure(monkeypatch):
    created = []

    class _FakeRouter:
        def __init__(self, config):
            self.closed = False
            created.append(self)

        async def close(self):
            self.closed = True

    async def _boom(model_router, research_prompt, output_dir):
        raise RuntimeError("pipeline blew up")

    monkeypatch.setattr(rs, "ModelRouter", _FakeRouter)
    monkeypatch.setattr(rs, "_run_pipeline", _boom)

    with pytest.raises(RuntimeError, match="pipeline blew up"):
        asyncio.run(rs.run_swarm("prompt", "unused-dir"))
    assert len(created) == 1
    assert created[0].closed is True
