"""Tests for ModelRouter: missing keys, retry policy, close(), bounded backoff."""
import types
from typing import Any

import httpx
import pytest

import orchestrator.models as models_mod
from orchestrator.models import MissingAPIKeyError, ModelRouter

PROVIDER_KEY_ENVS = [
    "GROQ_API_KEY",
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
]

PROVIDERS = [
    ("groq", "GROQ_API_KEY"),
    ("gemini", "GEMINI_API_KEY"),
    ("anthropic", "ANTHROPIC_API_KEY"),
    ("openrouter", "OPENROUTER_API_KEY"),
]


def make_router(**retry_overrides: Any) -> ModelRouter:
    retry = {"max_retries": 3, "base_delay": 0.0, "max_delay": 0.0}
    retry.update(retry_overrides)
    return ModelRouter(
        {"models": {"cheap": {"provider": "groq", "model": "test-model"}}, "retry": retry}
    )


def http_error(status: int) -> httpx.HTTPStatusError:
    req = httpx.Request("POST", "https://example.invalid/chat/completions")
    resp = httpx.Response(status, request=req)
    return httpx.HTTPStatusError(f"HTTP {status}", request=req, response=resp)


@pytest.fixture(autouse=True)
def _scrub_provider_keys(monkeypatch):
    for env_var in PROVIDER_KEY_ENVS:
        monkeypatch.delenv(env_var, raising=False)


# --- MissingAPIKeyError -----------------------------------------------------


@pytest.mark.parametrize("provider,env_var", PROVIDERS)
async def test_missing_key_message_names_env_var(provider, env_var):
    router = make_router()
    router.config["models"]["cheap"]["provider"] = provider
    try:
        with pytest.raises(MissingAPIKeyError) as excinfo:
            await router.call(model_tier="cheap", system="sys", user="usr")
        message = str(excinfo.value)
        assert env_var in message
        assert f"set the {env_var} environment variable" in message
        assert provider in message
    finally:
        await router.close()


async def test_missing_key_empty_env_value_raises(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    router = make_router()
    try:
        with pytest.raises(MissingAPIKeyError, match="GROQ_API_KEY"):
            await router.call(model_tier="cheap", system="sys", user="usr")
    finally:
        await router.close()


async def test_missing_key_fails_before_any_http_attempt(monkeypatch):
    attempts = 0

    async def spy(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        return {"text": "", "cost": 0.0, "tokens": 0}

    router = make_router()
    monkeypatch.setattr(router, "_do_call", spy)
    with pytest.raises(MissingAPIKeyError):
        await router.call(model_tier="cheap", system="sys", user="usr")
    assert attempts == 0
    await router.close()


# --- Retry behavior ---------------------------------------------------------


async def test_retry_500_then_success(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    router = make_router(max_retries=3, base_delay=0.0, max_delay=0.0)
    attempts = 0

    async def fake_do_call(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise http_error(500)
        return {"text": "ok", "cost": 0.01, "tokens": 10}

    monkeypatch.setattr(router, "_do_call", fake_do_call)
    result = await router.call(model_tier="cheap", system="sys", user="usr")
    assert result["text"] == "ok"
    assert attempts == 2
    await router.close()


async def test_retry_429_then_success(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    router = make_router(max_retries=3, base_delay=0.0, max_delay=0.0)
    attempts = 0

    async def fake_do_call(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise http_error(429)
        return {"text": "recovered", "cost": 0.0, "tokens": 0}

    monkeypatch.setattr(router, "_do_call", fake_do_call)
    result = await router.call(model_tier="cheap", system="sys", user="usr")
    assert result["text"] == "recovered"
    assert attempts == 2
    await router.close()


async def test_400_raises_immediately_without_retry(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    router = make_router(max_retries=3, base_delay=0.0, max_delay=0.0)
    attempts = 0

    async def fake_do_call(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        raise http_error(400)

    monkeypatch.setattr(router, "_do_call", fake_do_call)
    with pytest.raises(httpx.HTTPStatusError) as excinfo:
        await router.call(model_tier="cheap", system="sys", user="usr")
    assert excinfo.value.response.status_code == 400
    assert attempts == 1
    await router.close()


async def test_retry_exhaustion_raises_after_max_attempts(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    router = make_router(max_retries=2, base_delay=0.0, max_delay=0.0)
    attempts = 0

    async def fake_do_call(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        raise http_error(503)

    monkeypatch.setattr(router, "_do_call", fake_do_call)
    with pytest.raises(httpx.HTTPStatusError):
        await router.call(model_tier="cheap", system="sys", user="usr")
    assert attempts == 2
    await router.close()


# --- close() ----------------------------------------------------------------


async def test_close_is_idempotent():
    router = make_router()
    await router.close()
    await router.close()
    assert router.session.is_closed


async def test_context_manager_closes_then_explicit_close_still_safe():
    router = make_router()
    async with router as active:
        assert active is router
        assert not router.session.is_closed
    assert router.session.is_closed
    await router.close()


# --- Bounded backoff --------------------------------------------------------


def test_retry_config_values_are_clamped():
    router = make_router(max_retries=99, base_delay=-5.0, max_delay=-1.0)
    assert router._retry_config["max_retries"] == ModelRouter.MAX_RETRIES_CAP
    assert router._retry_config["base_delay"] == 0.0
    assert router._retry_config["max_delay"] >= router._retry_config["base_delay"]


def test_retry_config_max_delay_never_below_base_delay():
    router = make_router(max_retries=0, base_delay=10.0, max_delay=1.0)
    assert router._retry_config["max_retries"] == 1
    assert router._retry_config["max_delay"] == 10.0


async def test_sleep_delays_bounded_by_max_delay(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    router = make_router(max_retries=3, base_delay=1.0, max_delay=2.5)
    delays: list[float] = []

    async def fake_sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(models_mod, "asyncio", types.SimpleNamespace(sleep=fake_sleep))

    async def always_fail(*args, **kwargs):
        raise http_error(500)

    monkeypatch.setattr(router, "_do_call", always_fail)
    with pytest.raises(httpx.HTTPStatusError):
        await router.call(model_tier="cheap", system="sys", user="usr")

    # attempt 0 -> 1.0, attempt 1 -> 2.0; final attempt re-raises without sleeping.
    assert delays == [1.0, 2.0]
    assert all(d <= 2.5 for d in delays)
    await router.close()


# --- JSON guards ------------------------------------------------------------


def test_parse_json_invalid_body_raises_runtime_error():
    req = httpx.Request("GET", "https://example.invalid/x")
    resp = httpx.Response(200, text="<html>not json</html>", request=req)
    with pytest.raises(RuntimeError, match="Invalid JSON"):
        ModelRouter._parse_json(resp)


def test_parse_json_valid_body_returns_parsed_data():
    req = httpx.Request("GET", "https://example.invalid/x")
    resp = httpx.Response(200, json={"ok": True}, request=req)
    assert ModelRouter._parse_json(resp) == {"ok": True}
