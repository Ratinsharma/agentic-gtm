"""API server unit tests: secret redaction, rate-limit config, status/health shape.

Auth middleware behavior is covered by tests/test_api_auth_policy.py.
Everything here runs without binding a socket (bare instances via __new__).
"""
import asyncio
import json
import time
from datetime import datetime

from orchestrator.api_server import SwarmAPIServer, _redact

SECRET = "sk-live-do-not-leak"


def _bare_server(**attrs):
    server = SwarmAPIServer.__new__(SwarmAPIServer)
    for key, value in attrs.items():
        setattr(server, key, value)
    return server


def _server_for_requests():
    return _bare_server(
        start_time=time.time(),
        request_count=0,
        config={
            "models": {
                "cheap": {
                    "provider": "groq",
                    "api_key": "raw-secret",
                    "model": "gpt-oss-20b",
                }
            }
        },
    )


def test_redact_masks_key_like_values():
    redacted = _redact(
        {
            "api_key": SECRET,
            "API_TOKEN": "tok-1",
            "password": "pw-1",
            "client_secret": "sec-1",
            "host": "127.0.0.1",
            "model": "gpt-oss-20b",
        }
    )
    assert redacted["api_key"] == "***"
    assert redacted["API_TOKEN"] == "***"
    assert redacted["password"] == "***"
    assert redacted["client_secret"] == "***"
    assert redacted["host"] == "127.0.0.1"
    assert redacted["model"] == "gpt-oss-20b"
    assert SECRET not in json.dumps(redacted)


def test_redact_preserves_non_secret_values():
    cfg = {
        "host": "127.0.0.1",
        "port": 8080,
        "provider": "groq",
        "temperature": 0.3,
        "routing": {"scouts": "cheap"},
        "retry": {"max_retries": 3},
    }
    assert _redact(cfg) == cfg


def test_redact_recurses_into_nested_dicts_and_lists():
    redacted = _redact(
        {
            "models": {"groq": {"api_key": "leak-key", "model": "m"}},
            "headers": [{"x-auth-token": "leak-tok"}, {"accept": "json"}],
        }
    )
    assert redacted["models"]["groq"]["api_key"] == "***"
    assert redacted["models"]["groq"]["model"] == "m"
    assert redacted["headers"][0]["x-auth-token"] == "***"
    assert redacted["headers"][1]["accept"] == "json"
    blob = json.dumps(redacted)
    assert "leak-key" not in blob
    assert "leak-tok" not in blob


def test_redact_passes_through_scalars_and_non_string_keys():
    assert _redact("plain") == "plain"
    assert _redact(42) == 42
    assert _redact(None) is None
    assert _redact(True) is True
    assert _redact([{"token": "t"}, "plain", 5]) == [{"token": "***"}, "plain", 5]
    assert _redact({1: "v"}) == {1: "v"}


def test_rate_limit_config_present():
    assert SwarmAPIServer.RATE_LIMIT_WINDOW_SECONDS == 60
    assert SwarmAPIServer.RATE_LIMIT_MAX_REQUESTS == 120
    assert SwarmAPIServer.RATE_LIMIT_WINDOW_SECONDS > 0
    assert SwarmAPIServer.RATE_LIMIT_MAX_REQUESTS > 0


def _rate_server():
    return _bare_server(_rate_window_start=time.time(), _rate_window_count=0)


def test_rate_limited_allows_up_to_max_then_blocks():
    server = _rate_server()
    for _ in range(SwarmAPIServer.RATE_LIMIT_MAX_REQUESTS):
        assert server._rate_limited() is False
    assert server._rate_limited() is True


def test_rate_limit_window_resets_after_window_elapses():
    server = _rate_server()
    server._rate_window_count = SwarmAPIServer.RATE_LIMIT_MAX_REQUESTS + 1
    server._rate_window_start = time.time() - (
        SwarmAPIServer.RATE_LIMIT_WINDOW_SECONDS + 1
    )
    assert server._rate_limited() is False
    assert server._rate_window_count == 1


def test_status_handler_shape():
    server = _server_for_requests()
    resp = asyncio.run(server.handle_request({"action": "status"}))
    assert resp["status"] == "running"
    assert resp["request_count"] == 1
    assert resp["uptime_seconds"] >= 0
    assert isinstance(resp["config"], dict)


def test_status_is_default_action():
    server = _server_for_requests()
    resp = asyncio.run(server.handle_request({}))
    assert resp["status"] == "running"
    assert server.request_count == 1


def test_status_redacts_config_secrets():
    server = _server_for_requests()
    resp = asyncio.run(server.handle_request({"action": "status"}))
    cheap = resp["config"]["models"]["cheap"]
    assert cheap["api_key"] == "***"
    assert cheap["model"] == "gpt-oss-20b"
    assert "raw-secret" not in json.dumps(resp)


def test_health_handler_shape():
    server = _server_for_requests()
    resp = asyncio.run(server.handle_request({"action": "health"}))
    assert resp["status"] == "healthy"
    assert resp["uptime_seconds"] >= 0
    parsed = datetime.fromisoformat(resp["timestamp"])
    assert parsed.tzinfo is not None


def test_unknown_action_returns_error():
    server = _server_for_requests()
    resp = asyncio.run(server.handle_request({"action": "self_destruct"}))
    assert resp == {"error": "Unknown action: self_destruct"}
    assert server.request_count == 1
