"""MissingAPIKeyError must fail loudly and name the exact env var to set."""
import asyncio

import pytest

from orchestrator.models import MissingAPIKeyError, ModelRouter

PROVIDER_KEY_ENVS = [
    "GROQ_API_KEY",
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
]


@pytest.fixture(autouse=True)
def _scrub_provider_keys(monkeypatch):
    """Guarantee no provider key is present, regardless of the host env/.env."""
    for env_var in PROVIDER_KEY_ENVS:
        monkeypatch.delenv(env_var, raising=False)


async def _call_and_capture_error(provider: str) -> str:
    router = ModelRouter(
        {
            "models": {"cheap": {"provider": provider, "model": "test-model"}},
            "retry": {"max_retries": 1, "base_delay": 0.0, "max_delay": 0.0},
        }
    )
    try:
        with pytest.raises(MissingAPIKeyError) as excinfo:
            await router.call(model_tier="cheap", system="sys", user="usr")
        return str(excinfo.value)
    finally:
        await router.close()


@pytest.mark.parametrize(
    "provider,env_var",
    [
        ("groq", "GROQ_API_KEY"),
        ("gemini", "GEMINI_API_KEY"),
        ("anthropic", "ANTHROPIC_API_KEY"),
        ("openrouter", "OPENROUTER_API_KEY"),
    ],
)
def test_missing_key_raises_and_names_env_var(provider, env_var):
    message = asyncio.run(_call_and_capture_error(provider))
    assert env_var in message
    assert provider in message


def test_missing_key_error_type_and_default_provider():
    """Default provider path (no provider configured) is groq -> GROQ_API_KEY."""

    async def _run():
        router = ModelRouter(
            {"models": {"cheap": {}}, "retry": {"max_retries": 1, "base_delay": 0.0, "max_delay": 0.0}}
        )
        try:
            with pytest.raises(MissingAPIKeyError):
                await router.call(model_tier="cheap", system="sys", user="usr")
            return True
        finally:
            await router.close()

    assert asyncio.run(_run()) is True
