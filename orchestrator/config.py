"""Configuration for the multi-agent research swarm."""
import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

load_dotenv()

DEFAULT_CONFIG = {
    "models": {
        "cheap": {
            "provider": "anthropic",
            "model": "claude-haiku-5-5",
            "max_tokens": 4096,
            "temperature": 0.3,
        },
        "mid": {
            "provider": "gemini",
            "model": "gemini-2.5-flash",
            "max_tokens": 8192,
            "temperature": 0.3,
        },
        "strong": {
            "provider": "anthropic",
            "model": "claude-sonnet-5-5",
            "max_tokens": 8192,
            "temperature": 0.2,
        },
    },
    "routing": {
        "scouts": "cheap",
        "analysts": "mid",
        "critics": "mid",
        "synthesizer": "strong",
        "gtm_translator": "strong",
        "evaluator": "mid",
    },
    "retry": {
        "max_retries": 3,
        "base_delay": 1.0,
        "max_delay": 30.0,
    },
    "cost_tracking": True,
    "prompt_cache": False,
    "output_dir": "research-swarm/output",
}


def load_config(config_path: str | None = None) -> dict[str, Any]:
    """Load config from YAML file, falling back to defaults."""
    if config_path and Path(config_path).exists():
        with open(config_path) as f:
            user_config = yaml.safe_load(f)
        if user_config:
            return {**DEFAULT_CONFIG, **user_config}
    return DEFAULT_CONFIG


def get_api_key(provider: str) -> str | None:
    """Get API key from environment."""
    key_map = {
        "groq": "GROQ_API_KEY",
        "gemini": "GEMINI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }
    env_var = key_map.get(provider)
    if env_var:
        return os.environ.get(env_var)
    return None
