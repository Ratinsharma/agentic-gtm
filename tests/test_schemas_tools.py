"""Tests for orchestrator.schemas, orchestrator.tools.web, and scout tool wiring.

Network calls are mocked with httpx.MockTransport; no real HTTP is made.
"""
import httpx
import pytest
from pydantic import ValidationError

from orchestrator.agents import BlogScout, GitHubScout, arXivScout
from orchestrator.schemas import (
    Analysis,
    CriticScore,
    ScoutFinding,
    ScoutOutput,
    Synthesis,
)
from orchestrator.tools import arxiv_search, blog_rss, github_search, producthunt_search

# ─── SCHEMAS ───────────────────────────────────────────────────────────────


def test_scout_finding_defaults_and_bounds():
    finding = ScoutFinding(title="repo")
    assert finding.url == ""
    assert finding.source == ""
    assert finding.relevance_score == 0.0
    assert finding.notes == ""


def test_scout_finding_relevance_score_must_be_0_to_1():
    with pytest.raises(ValidationError):
        ScoutFinding(title="x", relevance_score=1.5)
    with pytest.raises(ValidationError):
        ScoutFinding(title="x", relevance_score=-0.1)
    ScoutFinding(title="x", relevance_score=1.0)


def test_scout_output_roundtrip():
    out = ScoutOutput(
        findings=[{"title": "t", "url": "u", "source": "github", "relevance_score": 0.9}]
    )
    data = out.model_dump()
    assert ScoutOutput.model_validate(data).findings[0].title == "t"


def test_simple_models():
    assert Analysis().confirmed_patterns == []
    assert CriticScore().score == 0.0
    assert Synthesis().solution_name == ""
    with pytest.raises(ValidationError):
        CriticScore(score=6.0)


# ─── GITHUB TOOL ───────────────────────────────────────────────────────────


def _github_transport(status=200, items=None):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"items": items or []})

    return httpx.MockTransport(handler)


async def test_github_search_parses_repositories():
    items = [
        {
            "full_name": "owner/repo",
            "html_url": "https://github.com/owner/repo",
            "description": "A repo",
        },
        {"name": "second", "html_url": "https://github.com/o/second"},
    ]
    findings = await github_search("ai agents", transport=_github_transport(items=items))
    assert len(findings) == 2
    assert findings[0]["title"] == "owner/repo"
    assert findings[0]["source"] == "github"
    assert findings[0]["relevance_score"] == 1.0
    assert findings[1]["relevance_score"] < 1.0
    assert findings[1]["notes"] == ""


async def test_github_search_error_returns_empty():
    findings = await github_search("q", transport=_github_transport(status=403))
    assert findings == []


async def test_github_search_empty_query_returns_empty():
    assert await github_search("   ") == []


# ─── ARXIV TOOL ────────────────────────────────────────────────────────────

_ATOM_ENTRY = (
    '<entry><title>  A Paper </title>'
    '<id>http://arxiv.org/abs/2401.00001v1</id>'
    '<summary>  Abstract text  </summary></entry>'
)


def _arxiv_transport(body: str, status: int = 200):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status,
            text=body,
            headers={"content-type": "application/atom+xml"},
        )

    return httpx.MockTransport(handler)


async def test_arxiv_search_parses_entries():
    atom = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom">'
        + _ATOM_ENTRY
        + "</feed>"
    )
    findings = await arxiv_search("multi agent", transport=_arxiv_transport(atom))
    assert len(findings) == 1
    assert findings[0]["title"] == "A Paper"
    assert findings[0]["url"] == "http://arxiv.org/abs/2401.00001v1"
    assert findings[0]["source"] == "arxiv"
    assert findings[0]["notes"] == "Abstract text"


async def test_arxiv_search_parse_error_returns_empty():
    findings = await arxiv_search("q", transport=_arxiv_transport("<not-xml"))
    assert findings == []


async def test_arxiv_search_http_error_returns_empty():
    findings = await arxiv_search("q", transport=_arxiv_transport("ignored", status=503))
    assert findings == []


async def test_arxiv_search_empty_query_returns_empty():
    assert await arxiv_search("") == []


# ─── STUBS ─────────────────────────────────────────────────────────────────


async def test_unimplemented_tools_return_empty():
    assert await producthunt_search("q") == []
    assert await blog_rss("q") == []


# ─── SCOUT WIRING ──────────────────────────────────────────────────────────


async def _patch_scout_tool(monkeypatch, name, impl):
    monkeypatch.setattr("orchestrator.agents." + name, impl)


async def test_github_scout_uses_tool_findings(monkeypatch):
    async def fake_tool(query, max_results=5):
        assert query == "EU AI Act tools"
        return [
            {"title": "t", "url": "u", "source": "github", "relevance_score": 0.8, "notes": "n"}
        ]

    await _patch_scout_tool(monkeypatch, "github_search", fake_tool)
    scout = GitHubScout(None)
    result = await scout.run("EU AI Act tools")
    assert result["source"] == "tool"
    assert result["findings"][0]["title"] == "t"
    assert result["agent"] == "GitHub Scout"


async def test_scout_falls_back_to_llm_and_validates_json(monkeypatch):
    async def empty_tool(query, max_results=5):
        return []

    await _patch_scout_tool(monkeypatch, "arxiv_search", empty_tool)
    scout = arXivScout(None)

    async def fake_call_model(prompt, system, model_tier="cheap", max_tokens=4096):
        payload = '{"findings": [{"title": "Paper", "url": "u", "relevance_score": 0.7}]}'
        return f"```json\n{payload}\n```"

    monkeypatch.setattr(scout, "call_model", fake_call_model)
    result = await scout.run("prompt")
    assert result["source"] == "llm"
    assert result["findings"][0]["title"] == "Paper"


async def test_scout_llm_bare_list_accepted(monkeypatch):
    async def empty_tool(query, max_results=5):
        return []

    await _patch_scout_tool(monkeypatch, "blog_rss", empty_tool)
    scout = BlogScout(None)

    async def fake_call_model(prompt, system, model_tier="cheap", max_tokens=4096):
        return '[{"title": "Post", "url": "u", "relevance_score": 0.5}]'

    monkeypatch.setattr(scout, "call_model", fake_call_model)
    result = await scout.run("prompt")
    assert result["source"] == "llm"
    assert result["findings"][0]["title"] == "Post"


async def test_scout_llm_validation_failure_keeps_raw_text(monkeypatch):
    async def empty_tool(query, max_results=5):
        return []

    await _patch_scout_tool(monkeypatch, "github_search", empty_tool)
    scout = GitHubScout(None)

    async def fake_call_model(prompt, system, model_tier="cheap", max_tokens=4096):
        return "Sorry, I could not find anything relevant."

    monkeypatch.setattr(scout, "call_model", fake_call_model)
    result = await scout.run("prompt")
    assert result["source"] == "llm_raw"
    assert result["findings"] == "Sorry, I could not find anything relevant."


async def test_scout_tool_exception_falls_back_to_llm(monkeypatch):
    async def boom(query, max_results=5):
        raise RuntimeError("network down")

    await _patch_scout_tool(monkeypatch, "github_search", boom)
    scout = GitHubScout(None)

    async def fake_call_model(prompt, system, model_tier="cheap", max_tokens=4096):
        return '{"findings": [{"title": "FromLLM", "url": "u", "relevance_score": 0.4}]}'

    monkeypatch.setattr(scout, "call_model", fake_call_model)
    result = await scout.run("prompt")
    assert result["source"] == "llm"
    assert result["findings"][0]["title"] == "FromLLM"


def test_json_candidate_extraction_helpers():
    from orchestrator.agents import _json_candidates, _strip_code_fences

    fenced = '```json\n{"a": 1}\n```'
    assert _strip_code_fences(fenced) == '{"a": 1}'
    assert _json_candidates("Here you go:\n" + fenced) == ['{"a": 1}']
    assert _json_candidates('[{"a": 1}]') == ['{"a": 1}', '[{"a": 1}]']
    assert _json_candidates("no json here") == ["no json here"]
