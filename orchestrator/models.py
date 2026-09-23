"""
Model Router — multi-provider LLM abstraction.
Supports Groq (cheap), Gemini (mid), Anthropic (strong), OpenRouter (fallback).
"""
import asyncio
import json
import logging
import os
import time
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class MissingAPIKeyError(Exception):
    """Raised when the API key for a provider is not set."""


class ModelRouter:
    """Routes LLM calls across providers with retry and cost tracking."""

    PROVIDERS: dict[str, dict[str, Any]] = {
        "groq": {
            "base_url": "https://api.groq.com/openai/v1",
            "api_key_env": "GROQ_API_KEY",
            "cost_per_1m": 0.075,
        },
        "gemini": {
            "base_url": "https://generativelanguage.googleapis.com/v1beta",
            "api_key_env": "GEMINI_API_KEY",
            "cost_per_1m": 0.15,
        },
        "anthropic": {
            "base_url": "https://api.anthropic.com/v1",
            "api_key_env": "ANTHROPIC_API_KEY",
            "cost_per_1m": 3.0,
        },
        "openrouter": {
            "base_url": "https://openrouter.ai/api/v1",
            "api_key_env": "OPENROUTER_API_KEY",
            "cost_per_1m": 0.25,
        },
    }

    MAX_RETRIES_CAP = 3

    def __init__(self, config: dict):
        self.config = config
        self.session = httpx.AsyncClient(timeout=120.0)
        self.total_cost = 0.0
        self.total_tokens = 0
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

    async def call(
        self,
        model_tier: str,
        system: str,
        user: str,
        max_tokens: int = 4096,
        temperature: float = 0.3,
    ) -> dict[str, Any]:
        """Call the configured model for the given tier."""
        model_config = self.config.get("models", {}).get(model_tier, {})
        provider_name = model_config.get("provider", "groq")
        model_id = model_config.get("model", "gpt-oss-20b")

        provider = self.PROVIDERS.get(provider_name)
        if not provider:
            raise ValueError(f"Unknown provider: {provider_name}")

        api_key = os.environ.get(provider["api_key_env"])
        if not api_key:
            raise MissingAPIKeyError(
                f"Missing API key for provider '{provider_name}': "
                f"set the {provider['api_key_env']} environment variable"
            )

        for attempt in range(self._retry_config["max_retries"]):
            try:
                return await self._do_call(
                    provider, api_key, model_id, system, user, max_tokens, temperature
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
        self, provider, api_key, model_id, system, user, max_tokens, temperature
    ) -> dict[str, Any]:
        """Make the actual HTTP call."""
        if provider is self.PROVIDERS["anthropic"]:
            return await self._call_anthropic(api_key, model_id, system, user, max_tokens, temperature)
        elif provider is self.PROVIDERS["gemini"]:
            return await self._call_gemini(api_key, model_id, system, user, max_tokens, temperature)
        else:
            return await self._call_openai_compatible(provider, api_key, model_id, system, user, max_tokens, temperature)

    async def _call_openai_compatible(self, provider, api_key, model_id, system, user, max_tokens, temperature):
        """OpenAI-compatible API (Groq, OpenRouter)."""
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
        tokens = data.get("usage", {}).get("total_tokens", 0)
        cost = (tokens / 1_000_000) * provider["cost_per_1m"]

        self.total_tokens += tokens
        self.total_cost += cost

        return {"text": text, "cost": cost, "tokens": tokens}

    async def _call_anthropic(self, api_key, model_id, system, user, max_tokens, temperature):
        """Anthropic Messages API."""
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model_id,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }

        resp = await self.session.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = self._parse_json(resp)

        text = data["content"][0]["text"]
        tokens = data.get("usage", {}).get("output_tokens", 0) + data.get("usage", {}).get("input_tokens", 0)
        cost = (tokens / 1_000_000) * 3.0

        self.total_tokens += tokens
        self.total_cost += cost

        return {"text": text, "cost": cost, "tokens": tokens}

    async def _call_gemini(self, api_key, model_id, system, user, max_tokens, temperature):
        """Google Gemini API."""
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent"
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
        tokens = data.get("usageMetadata", {}).get("totalTokenCount", 0)
        cost = (tokens / 1_000_000) * 0.15

        self.total_tokens += tokens
        self.total_cost += cost

        return {"text": text, "cost": cost, "tokens": tokens}

    async def close(self) -> None:
        """Close the underlying HTTP client. Idempotent; safe to call repeatedly."""
        if not self.session.is_closed:
            await self.session.aclose()

    async def __aenter__(self) -> "ModelRouter":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()
