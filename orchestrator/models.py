"""Model router — multi-provider LLM calls with priced or unknown cost.

Official Anthropic docs prefer the ``anthropic`` SDK ``messages.parse``, which
sends ``output_config.format``. This module sends that HTTP body directly.
The SDK is not a dependency: ``requirements.lock`` is hash-pinned and CI checks
it against ``requirements.txt``, so this phase does not add the package.

Prices come from ``pricing.json`` (loaded when a router is constructed, not at
import). A used bucket with a null price, a model with no row, or any
cache-write tokens (write prices are not stored) yields cost ``"unknown"``.
Unknown cost is not added to ``total_cost`` and does not count as zero.
"""
import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

ANTHROPIC_VERSION = "2023-06-01"
_TRUTHY = frozenset({"1", "true", "yes", "on"})
_FALSY = frozenset({"0", "false", "no", "off"})
_DEFAULT_MODEL_BY_PROVIDER = {
    "groq": "openai/gpt-oss-20b",
    "gemini": "gemini-2.5-flash",
    "anthropic": "claude-sonnet-5-5",
}


class MissingAPIKeyError(Exception):
    """Raised when the API key for a provider is not set."""


def anthropic_headers(api_key: str) -> dict[str, str]:
    """Headers for every Anthropic Messages call. No structured-output beta header.

    Structured outputs are GA via ``output_config.format``. The deprecated
    ``output_format`` beta header is intentionally absent.
    """
    return {
        "x-api-key": api_key,
        "anthropic-version": ANTHROPIC_VERSION,
        "content-type": "application/json",
    }


def load_pricing(path: Path | None = None) -> dict[str, Any]:
    """Load ``pricing.json`` from this package (or ``path`` in tests)."""
    pricing_path = path or Path(__file__).with_name("pricing.json")
    with pricing_path.open(encoding="utf-8") as handle:
        loaded = json.load(handle)
    if not isinstance(loaded, dict):
        raise ValueError(f"pricing file {pricing_path} must be a JSON object")
    return loaded


def compute_cost(
    pricing: dict[str, Any],
    model_id: str,
    *,
    input_tokens: int,
    output_tokens: int,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
) -> float | str:
    """USD for one call, or ``"unknown"`` when a used bucket has no verified price.

    Haiku's long-context band applies when fresh input plus cache-read tokens
    is strictly greater than ``long_context.above_tokens``. Cache-write tokens
    are never priced here.
    """
    if (
        cache_write_tokens > 0
        or input_tokens < 0
        or output_tokens < 0
        or cache_read_tokens < 0
        or cache_write_tokens < 0
    ):
        return "unknown"
    models = pricing.get("models")
    entry = models.get(model_id) if isinstance(models, dict) else None
    if not isinstance(entry, dict):
        return "unknown"
    band = _price_band(entry, input_tokens + cache_read_tokens)
    total = 0.0
    for tokens, price in (
        (input_tokens, band.get("input_per_1m")),
        (output_tokens, band.get("output_per_1m")),
        (cache_read_tokens, band.get("cache_read_per_1m")),
    ):
        if tokens == 0:
            continue
        if isinstance(price, bool) or not isinstance(price, (int, float)):
            return "unknown"
        total += (tokens / 1_000_000) * float(price)
    return total


def _price_band(entry: dict[str, Any], prompt_tokens: int) -> dict[str, Any]:
    long_context = entry.get("long_context")
    if isinstance(long_context, dict):
        above = long_context.get("above_tokens")
        if isinstance(above, int) and not isinstance(above, bool) and prompt_tokens > above:
            return long_context
    return entry


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not value.is_integer():
        return None
    return int(value)


class ModelRouter:
    """Routes LLM calls across providers with retry and cost tracking."""

    PROVIDERS: dict[str, dict[str, Any]] = {
        "groq": {
            "base_url": "https://api.groq.com/openai/v1",
            "api_key_env": "GROQ_API_KEY",
        },
        "gemini": {
            "base_url": "https://generativelanguage.googleapis.com/v1beta",
            "api_key_env": "GEMINI_API_KEY",
        },
        "anthropic": {
            "base_url": "https://api.anthropic.com/v1",
            "api_key_env": "ANTHROPIC_API_KEY",
        },
        "openrouter": {
            "base_url": "https://openrouter.ai/api/v1",
            "api_key_env": "OPENROUTER_API_KEY",
        },
    }

    MAX_RETRIES_CAP = 3

    def __init__(self, config: dict, *, pricing: dict[str, Any] | None = None):
        self.config = config
        self.pricing = load_pricing() if pricing is None else pricing
        self.session = httpx.AsyncClient(timeout=120.0)
        self.total_cost = 0.0
        self.total_tokens = 0
        self.unpriced_calls = 0
        raw_retry = config.get("retry", {}) or {}
        base_delay = max(float(raw_retry.get("base_delay", 1.0)), 0.0)
        max_delay = max(float(raw_retry.get("max_delay", 30.0)), base_delay)
        self._retry_config: dict[str, Any] = {
            "max_retries": max(
                1, min(int(raw_retry.get("max_retries", 3)), self.MAX_RETRIES_CAP)
            ),
            "base_delay": base_delay,
            "max_delay": max_delay,
        }

    def prompt_cache_enabled(self) -> bool:
        """``AGTM_PROMPT_CACHE`` wins when set; otherwise config ``prompt_cache`` (default off)."""
        raw = os.environ.get("AGTM_PROMPT_CACHE")
        if raw is not None:
            value = raw.strip().casefold()
            if value in _TRUTHY:
                return True
            if value in _FALSY:
                return False
        return bool(self.config.get("prompt_cache", False))

    async def call(
        self,
        model_tier: str,
        system: str,
        user: str,
        max_tokens: int = 4096,
        temperature: float = 0.3,
        *,
        response_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Call the configured model for the given tier.

        ``response_schema`` is sent only to Anthropic, as ``output_config.format``.
        Other providers ignore it. The parameter is keyword-only so existing
        positional callers stay valid.
        """
        model_config = self.config.get("models", {}).get(model_tier, {})
        provider_name = model_config.get("provider", "groq")
        provider = self.PROVIDERS.get(provider_name)
        if not provider:
            raise ValueError(f"Unknown provider: {provider_name}")

        api_key = os.environ.get(provider["api_key_env"])
        if not api_key:
            raise MissingAPIKeyError(
                f"Missing API key for provider '{provider_name}': "
                f"set the {provider['api_key_env']} environment variable"
            )

        configured_model = model_config.get("model")
        if configured_model:
            model_id = configured_model
        else:
            model_id = _DEFAULT_MODEL_BY_PROVIDER.get(provider_name)
            if model_id is None:
                raise ValueError(
                    f"No default model id for provider '{provider_name}'. "
                    "Set models.<tier>.model explicitly."
                )

        for attempt in range(self._retry_config["max_retries"]):
            try:
                return await self._do_call(
                    provider,
                    api_key,
                    model_id,
                    system,
                    user,
                    max_tokens,
                    temperature,
                    response_schema=response_schema,
                )
            except httpx.HTTPStatusError as e:
                status = e.response.status_code
                if status != 429 and status < 500:
                    raise
                if attempt >= self._retry_config["max_retries"] - 1:
                    raise
                delay = min(
                    self._retry_config["base_delay"] * (2 ** attempt),
                    self._retry_config["max_delay"],
                )
                logger.warning(
                    "Transient HTTP %s from provider '%s' "
                    "(attempt %s/%s); retrying in %.2fs",
                    status,
                    provider_name,
                    attempt + 2,
                    self._retry_config["max_retries"],
                    delay,
                )
                await asyncio.sleep(delay)
        raise RuntimeError(
            f"Model call to provider '{provider_name}' failed after "
            f"{self._retry_config['max_retries']} attempts"
        )

    @staticmethod
    def _parse_json(resp: httpx.Response) -> Any:
        try:
            return resp.json()
        except ValueError as e:
            body = resp.text[:200]
            raise RuntimeError(
                f"Invalid JSON from {resp.url} (HTTP {resp.status_code}): {body}"
            ) from e

    async def _do_call(
        self,
        provider,
        api_key,
        model_id,
        system,
        user,
        max_tokens,
        temperature,
        response_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Make the actual HTTP call."""
        if provider is self.PROVIDERS["anthropic"]:
            return await self._call_anthropic(
                api_key,
                model_id,
                system,
                user,
                max_tokens,
                temperature,
                response_schema,
            )
        if provider is self.PROVIDERS["gemini"]:
            return await self._call_gemini(api_key, model_id, system, user, max_tokens, temperature)
        return await self._call_openai_compatible(
            provider, api_key, model_id, system, user, max_tokens, temperature
        )

    def _account(self, text: str, cost: float | str, tokens: int) -> dict[str, Any]:
        safe_tokens = tokens if isinstance(tokens, int) and tokens > 0 else 0
        self.total_tokens += safe_tokens
        if isinstance(cost, str):
            self.unpriced_calls += 1
            reported: float | str = "unknown"
        else:
            self.total_cost += cost
            reported = cost
        return {"text": text, "cost": reported, "tokens": safe_tokens}

    async def _call_openai_compatible(
        self, provider, api_key, model_id, system, user, max_tokens, temperature
    ):
        """OpenAI-compatible API (Groq, OpenRouter).

        ``prompt_tokens`` includes cached tokens. ``prompt_tokens_details.cached_tokens``
        is the subset, billed at the cache-read price when one is verified.
        """
        url = f"{provider['base_url']}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        resp = await self.session.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = self._parse_json(resp)

        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage") if isinstance(data, dict) else None
        cost, tokens = _openai_usage_cost(self.pricing, model_id, usage)
        return self._account(text, cost, tokens)

    async def _call_anthropic(
        self,
        api_key,
        model_id,
        system,
        user,
        max_tokens,
        temperature,
        response_schema: dict[str, Any] | None = None,
    ):
        """Anthropic Messages API.

        ``input_tokens`` excludes cache reads. Cache reads are
        ``cache_read_input_tokens``. Any ``cache_creation_input_tokens`` makes
        the cost unknown because write prices are not in ``pricing.json``.
        """
        url = "https://api.anthropic.com/v1/messages"
        headers = anthropic_headers(api_key)
        if self.prompt_cache_enabled():
            system_payload: str | list[dict[str, Any]] = [
                {
                    "type": "text",
                    "text": system,
                    "cache_control": {"type": "ephemeral"},
                }
            ]
        else:
            system_payload = system
        payload: dict[str, Any] = {
            "model": model_id,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "system": system_payload,
            "messages": [{"role": "user", "content": user}],
        }
        if response_schema is not None:
            payload["output_config"] = {
                "format": {"type": "json_schema", "schema": response_schema}
            }

        resp = await self.session.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = self._parse_json(resp)

        text = _anthropic_text(data)
        usage = data.get("usage") if isinstance(data, dict) else None
        cost, tokens = _anthropic_usage_cost(self.pricing, model_id, usage)
        return self._account(text, cost, tokens)

    async def _call_gemini(self, api_key, model_id, system, user, max_tokens, temperature):
        """Google Gemini API.

        ``promptTokenCount`` is treated as total input including cache.
        ``cachedContentTokenCount`` is the cached subset. A response that only
        reports ``totalTokenCount`` is unknown: the split is not in the payload.
        """
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_id}:generateContent"
        )
        payload = {
            "contents": [{"parts": [{"text": f"{system}\n\n{user}"}]}],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature,
            },
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }

        resp = await self.session.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = self._parse_json(resp)

        text = data["candidates"][0]["content"]["parts"][0]["text"]
        usage = data.get("usageMetadata") if isinstance(data, dict) else None
        cost, tokens = _gemini_usage_cost(self.pricing, model_id, usage)
        return self._account(text, cost, tokens)

    async def close(self) -> None:
        """Close the underlying HTTP client. Idempotent; safe to call repeatedly."""
        if not self.session.is_closed:
            await self.session.aclose()

    async def __aenter__(self) -> "ModelRouter":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()


def _anthropic_text(data: Any) -> str:
    content = data.get("content") if isinstance(data, dict) else None
    if not isinstance(content, list):
        return ""
    texts: list[str] = []
    for block in content:
        if (
            isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ):
            texts.append(block["text"])
    if texts:
        return "".join(texts)
    if content and isinstance(content[0], dict) and isinstance(content[0].get("text"), str):
        return content[0]["text"]
    return ""


def _anthropic_usage_cost(
    pricing: dict[str, Any], model_id: str, usage: Any
) -> tuple[float | str, int]:
    if not isinstance(usage, dict) or not usage:
        return "unknown", 0
    input_tokens = _as_int(usage.get("input_tokens"))
    output_tokens = _as_int(usage.get("output_tokens"))
    cache_read = _as_int(usage.get("cache_read_input_tokens", 0))
    cache_write = _as_int(usage.get("cache_creation_input_tokens", 0))
    if None in (input_tokens, output_tokens, cache_read, cache_write):
        return "unknown", 0
    assert input_tokens is not None
    assert output_tokens is not None
    assert cache_read is not None
    assert cache_write is not None
    tokens = input_tokens + output_tokens + cache_read + cache_write
    cost = compute_cost(
        pricing,
        model_id,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
    )
    return cost, tokens


def _openai_usage_cost(
    pricing: dict[str, Any], model_id: str, usage: Any
) -> tuple[float | str, int]:
    if not isinstance(usage, dict):
        return "unknown", 0
    prompt = _as_int(usage.get("prompt_tokens"))
    completion = _as_int(usage.get("completion_tokens"))
    total = _as_int(usage.get("total_tokens"))
    if prompt is None or completion is None:
        return "unknown", total or 0
    details = usage.get("prompt_tokens_details")
    cached_raw = 0
    if isinstance(details, dict) and "cached_tokens" in details:
        cached = _as_int(details.get("cached_tokens"))
        if cached is None:
            return "unknown", total or (prompt + completion)
        cached_raw = cached
    if cached_raw > prompt or cached_raw < 0:
        return "unknown", total or (prompt + completion)
    cost = compute_cost(
        pricing,
        model_id,
        input_tokens=prompt - cached_raw,
        output_tokens=completion,
        cache_read_tokens=cached_raw,
    )
    return cost, total if total is not None else prompt + completion


def _gemini_usage_cost(
    pricing: dict[str, Any], model_id: str, usage: Any
) -> tuple[float | str, int]:
    if not isinstance(usage, dict):
        return "unknown", 0
    prompt = _as_int(usage.get("promptTokenCount"))
    candidates = _as_int(usage.get("candidatesTokenCount"))
    total = _as_int(usage.get("totalTokenCount"))
    if prompt is None or candidates is None:
        return "unknown", total or 0
    cached = 0
    if "cachedContentTokenCount" in usage:
        parsed = _as_int(usage.get("cachedContentTokenCount"))
        if parsed is None:
            return "unknown", total or (prompt + candidates)
        cached = parsed
    if cached > prompt or cached < 0:
        return "unknown", total or (prompt + candidates)
    cost = compute_cost(
        pricing,
        model_id,
        input_tokens=prompt - cached,
        output_tokens=candidates,
        cache_read_tokens=cached,
    )
    return cost, total if total is not None else prompt + candidates
