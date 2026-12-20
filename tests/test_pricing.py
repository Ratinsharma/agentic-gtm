"""Pricing: separate input/output/cache cost, unknown path, no network."""
import json

import httpx
import pytest

from orchestrator.agents import (
    EVALUATOR_RESPONSE_SCHEMA,
    SCOUT_RESPONSE_SCHEMA,
    Evaluator,
    GitHubScout,
)
from orchestrator.models import (
    ModelRouter,
    anthropic_headers,
    compute_cost,
    load_pricing,
)

SONNET = {
    "input_per_1m": 2.0,
    "output_per_1m": 10.0,
    "cache_read_per_1m": 0.1,
}
INJECTED = {"models": {"claude-sonnet-5-5": SONNET}}


def test_anthropic_headers_are_centralized_and_have_no_beta():
    headers = anthropic_headers("test-key")
    assert headers == {
        "x-api-key": "test-key",
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    assert "anthropic-beta" not in headers


def test_separate_input_output_and_cache_read_cost():
    cost = compute_cost(
        INJECTED,
        "claude-sonnet-5-5",
        input_tokens=1_000_000,
        output_tokens=2_000_000,
        cache_read_tokens=500_000,
    )
    assert cost == pytest.approx(22.05)


def test_null_price_is_unknown_and_not_zero():
    pricing = {
        "models": {
            "gemini-2.5-flash": {
                "input_per_1m": None,
                "output_per_1m": None,
                "cache_read_per_1m": None,
            }
        }
    }
    assert (
        compute_cost(pricing, "gemini-2.5-flash", input_tokens=1000, output_tokens=50)
        == "unknown"
    )


def test_cache_write_is_unknown():
    assert (
        compute_cost(
            INJECTED,
            "claude-sonnet-5-5",
            input_tokens=10,
            output_tokens=10,
            cache_write_tokens=5,
        )
        == "unknown"
    )


def test_committed_prices_are_sourced_or_null():
    pricing = load_pricing()
    sonnet = pricing["models"]["claude-sonnet-5-5"]
    assert sonnet["input_per_1m"] == 2.0
    assert sonnet["output_per_1m"] == 10.0
    assert sonnet["cache_read_per_1m"] == 0.1
    assert sonnet["source_url"] == "https://platform.claude.com/docs/en/about-claude/pricing"
    assert sonnet["retrieved_on"] == "2026-12-20"
    haiku = pricing["models"]["claude-haiku-5-5"]
    assert haiku["input_per_1m"] == 0.1
    assert haiku["output_per_1m"] == 0.5
    assert haiku["cache_read_per_1m"] == 0.01
    assert haiku["source_url"] == sonnet["source_url"]
    assert haiku["retrieved_on"] == "2026-12-20"
    groq = pricing["models"]["openai/gpt-oss-20b"]
    assert groq["input_per_1m"] == 0.17
    assert groq["output_per_1m"] == 0.36
    assert groq["cache_read_per_1m"] == 0.09
    assert groq["source_url"] == "https://console.groq.com/docs/model/openai/gpt-oss-20b"
    assert groq["retrieved_on"] == "2026-12-20"
    gemini = pricing["models"]["gemini-2.5-flash"]
    assert gemini["input_per_1m"] is None
    assert gemini["output_per_1m"] is None
    assert gemini["cache_read_per_1m"] is None
    assert gemini["source_url"] is None


def test_haiku_long_context_band_is_strictly_above_100k():
    pricing = load_pricing()
    short = compute_cost(
        pricing, "claude-haiku-5-5", input_tokens=100_000, output_tokens=0
    )
    long = compute_cost(
        pricing, "claude-haiku-5-5", input_tokens=100_001, output_tokens=0
    )
    assert short == pytest.approx(0.01)
    assert long == pytest.approx(100_001 / 1_000_000 * 0.5)


def _install_transport(router: ModelRouter, handler) -> tuple[httpx.AsyncClient, httpx.AsyncClient]:
    original = router.session
    router.session = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return original, router.session


async def test_anthropic_call_sends_schema_and_prices_usage(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.delenv("AGTM_PROMPT_CACHE", raising=False)
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["headers"] = request.headers
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "{\"ok\": true}"}],
                "usage": {
                    "input_tokens": 1_000_000,
                    "output_tokens": 2_000_000,
                    "cache_read_input_tokens": 500_000,
                },
            },
        )

    router = ModelRouter(
        {
            "models": {"strong": {"provider": "anthropic", "model": "claude-sonnet-5-5"}},
            "prompt_cache": False,
            "retry": {"max_retries": 1, "base_delay": 0, "max_delay": 0},
        },
        pricing=INJECTED,
    )
    original, client = _install_transport(router, handler)
    try:
        result = await router.call(
            "strong",
            "system text",
            "user text",
            response_schema={"type": "object", "additionalProperties": False},
        )
    finally:
        await client.aclose()
        await original.aclose()

    assert result["cost"] == pytest.approx(22.05)
    assert router.total_cost == pytest.approx(22.05)
    assert router.unpriced_calls == 0
    assert seen["headers"]["x-api-key"] == "test-key"
    assert seen["headers"]["anthropic-version"] == "2023-06-01"
    assert seen["headers"]["content-type"].startswith("application/json")
    assert "anthropic-beta" not in seen["headers"]
    assert seen["body"]["system"] == "system text"
    assert "cache_control" not in json.dumps(seen["body"])
    assert seen["body"]["output_config"]["format"]["type"] == "json_schema"
    assert seen["body"]["output_config"]["format"]["schema"]["type"] == "object"


async def test_prompt_cache_flag_adds_cache_control(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.delenv("AGTM_PROMPT_CACHE", raising=False)
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "ok"}],
                "usage": {"input_tokens": 0, "output_tokens": 0},
            },
        )

    router = ModelRouter(
        {
            "models": {"cheap": {"provider": "anthropic", "model": "claude-haiku-5-5"}},
            "prompt_cache": True,
            "retry": {"max_retries": 1, "base_delay": 0, "max_delay": 0},
        },
        pricing={"models": {"claude-haiku-5-5": {"input_per_1m": 0.1, "output_per_1m": 0.5, "cache_read_per_1m": 0.01}}},
    )
    original, client = _install_transport(router, handler)
    try:
        result = await router.call("cheap", "cached system", "user")
    finally:
        await client.aclose()
        await original.aclose()
    block = seen["body"]["system"][0]
    assert block["cache_control"] == {"type": "ephemeral"}
    assert block["text"] == "cached system"
    assert result["cost"] == 0.0


async def test_null_prices_do_not_hit_network_and_stay_unknown(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("AGTM_PROMPT_CACHE", raising=False)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "hi"}]}}],
                "usageMetadata": {"totalTokenCount": 40},
            },
        )

    router = ModelRouter(
        {
            "models": {"mid": {"provider": "gemini", "model": "gemini-2.5-flash"}},
            "retry": {"max_retries": 1, "base_delay": 0, "max_delay": 0},
        },
        pricing={
            "models": {
                "gemini-2.5-flash": {
                    "input_per_1m": None,
                    "output_per_1m": None,
                    "cache_read_per_1m": None,
                }
            }
        },
    )
    original, client = _install_transport(router, handler)
    try:
        result = await router.call("mid", "sys", "usr")
    finally:
        await client.aclose()
        await original.aclose()
    assert result["cost"] == "unknown"
    assert router.total_cost == 0.0
    assert router.unpriced_calls == 1


async def test_groq_omitted_model_uses_verified_id(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "ok"}}],
                "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 0, "total_tokens": 1_000_000},
            },
        )

    router = ModelRouter(
        {
            "models": {"cheap": {"provider": "groq"}},
            "retry": {"max_retries": 1, "base_delay": 0, "max_delay": 0},
        },
        pricing={
            "models": {
                "openai/gpt-oss-20b": {
                    "input_per_1m": 0.17,
                    "output_per_1m": 0.36,
                    "cache_read_per_1m": 0.09,
                }
            }
        },
    )
    original, client = _install_transport(router, handler)
    try:
        result = await router.call("cheap", "sys", "usr")
    finally:
        await client.aclose()
        await original.aclose()
    assert seen["body"]["model"] == "openai/gpt-oss-20b"
    assert result["cost"] == pytest.approx(0.17)


async def test_scout_schema_strips_fences_and_unknown_cost_is_not_added():
    class FakeRouter:
        def __init__(self):
            self.kwargs = None

        async def call(self, **kwargs):
            self.kwargs = kwargs
            return {
                "text": "```json\n{\"findings\": []}\n```",
                "cost": "unknown",
                "tokens": 4,
            }

    router = FakeRouter()
    scout = GitHubScout(router)  # type: ignore[arg-type]
    text = await scout.call_model("prompt", "system", "cheap")
    assert router.kwargs is not None
    assert router.kwargs["response_schema"] is SCOUT_RESPONSE_SCHEMA
    assert text == '{"findings": []}'
    assert scout.cost == 0.0
    assert scout.to_dict()["cost"] == "unknown"

    evaluator = Evaluator(router)  # type: ignore[arg-type]
    await evaluator.call_model("prompt", "system", "mid")
    assert router.kwargs["response_schema"] is EVALUATOR_RESPONSE_SCHEMA
    assert router.kwargs["response_schema"]["properties"]["decision"]["enum"] == [
        "APPROVED",
        "RETURN",
        "REJECT",
    ]
