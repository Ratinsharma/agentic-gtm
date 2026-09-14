"""
Model Router — multi-provider LLM abstraction.
Supports Groq (cheap), Gemini (mid), Anthropic (strong), OpenRouter (fallback).
"""
import asyncio
import json
import os
import time
from typing import Any

import httpx


class ModelRouter:
    """Routes LLM calls across providers with retry and cost tracking."""

    PROVIDERS = {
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

    def __init__(self, config: dict):
        self.config = config
        self.session = httpx.AsyncClient(timeout=120.0)
        self.total_cost = 0.0
        self.total_tokens = 0
        self._retry_config = config.get("retry", {
            "max_retries": 3,
            "base_delay": 1.0,
            "max_delay": 30.0,
        })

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
            # Fallback to any available key
            for p in self.PROVIDERS.values():
                api_key = os.environ.get(p["api_key_env"])
                if api_key:
                    break
            if not api_key:
                return {"text": "", "cost": 0, "tokens": 0, "error": "No API key"}

        # Retry loop
        for attempt in range(self._retry_config["max_retries"]):
            try:
                result = await self._do_call(
                    provider, api_key, model_id, system, user, max_tokens, temperature
                )
                return result
            except Exception as e:
                if attempt < self._retry_config["max_retries"] - 1:
                    delay = min(
                        self._retry_config["base_delay"] * (2 ** attempt),
                        self._retry_config["max_delay"],
                    )
                    await asyncio.sleep(delay)
                else:
                    raise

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
        data = resp.json()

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
        data = resp.json()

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
        data = resp.json()

        text = data["candidates"][0]["content"]["parts"][0]["text"]
        tokens = data.get("usageMetadata", {}).get("totalTokenCount", 0)
        cost = (tokens / 1_000_000) * 0.15

        self.total_tokens += tokens
        self.total_cost += cost

        return {"text": text, "cost": cost, "tokens": tokens}

    async def close(self):
        await self.session.aclose()
