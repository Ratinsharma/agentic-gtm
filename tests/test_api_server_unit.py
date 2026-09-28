"""API server unit tests: secret redaction, rate-limit config, status/health shape,
and the 4xx/5xx status mapping for error bodies.

Auth middleware behavior is covered by tests/test_api_auth_policy.py.
Everything here runs without binding a socket (bare instances via __new__).
"""
import asyncio
import json
import time
from datetime import datetime

from orchestrator.api_server import (
    DOWNSTREAM_ERROR_STATUS,
    MAX_BODY_BYTES,
    ApiError,
    SwarmAPIServer,
    _is_loopback,
    _redact,
)

SECRET = "sk-live-do-not-leak"


def _bare_server(**attrs):
    server = SwarmAPIServer.__new__(SwarmAPIServer)
    for key, value in attrs.items():
        setattr(server, key, value)
    return server


class _StubBreaker:
    class _State:
        value = "closed"

    state = _State()


class _StubOrchestrator:
    metrics = {"runs": 0}
    circuit_breakers = {"scout": _StubBreaker()}
    contracts = {"scout": object(), "analyst": object()}


def _server_for_requests():
    return _bare_server(
        start_time=time.time(),
        request_count=0,
        orchestrator=_StubOrchestrator(),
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
    return _bare_server(_rate_windows={})


def test_caller_id_never_uses_the_raw_credential():
    class _Request:
        remote = None

        def __init__(self, auth):
            self.headers = {"Authorization": auth}

    server = _bare_server()
    assert server._caller_id(_Request("Bearer secret-token-value")).startswith("token:")
    assert "secret-token-value" not in server._caller_id(_Request("Bearer secret-token-value"))
    # The same token always maps to the same bucket; a different one does not.
    assert server._caller_id(_Request("Bearer a")) == server._caller_id(_Request("Bearer a"))
    assert server._caller_id(_Request("Bearer a")) != server._caller_id(_Request("Bearer b"))


def test_caller_id_prefers_the_socket_peer():
    class _Request:
        remote = "203.0.113.7"
        headers = {"Authorization": "Bearer secret"}

    assert _bare_server()._caller_id(_Request()) == "peer:203.0.113.7"


def test_rate_limited_allows_up_to_max_then_blocks():
    server = _rate_server()
    for _ in range(SwarmAPIServer.RATE_LIMIT_MAX_REQUESTS):
        assert server._rate_limited("peer:1.2.3.4")[0] is False
    limited, retry_after = server._rate_limited("peer:1.2.3.4")
    assert limited is True
    assert retry_after > 0, "a 429 must tell the client when to come back"


def test_rate_limit_is_per_caller():
    """One noisy caller must not deny service to everyone else."""
    server = _rate_server()
    for _ in range(SwarmAPIServer.RATE_LIMIT_MAX_REQUESTS + 1):
        server._rate_limited("peer:noisy")
    assert server._rate_limited("peer:noisy")[0] is True
    assert server._rate_limited("peer:quiet")[0] is False


def test_rate_limit_window_expires_old_hits():
    server = _rate_server()
    for _ in range(SwarmAPIServer.RATE_LIMIT_MAX_REQUESTS):
        server._rate_limited("peer:1.2.3.4")
    # Age every recorded hit past the window.
    stale = time.time() - (SwarmAPIServer.RATE_LIMIT_WINDOW_SECONDS + 1)
    server._rate_windows = {"peer:1.2.3.4": [stale] * SwarmAPIServer.RATE_LIMIT_MAX_REQUESTS}
    assert server._rate_limited("peer:1.2.3.4")[0] is False
    assert len(server._rate_windows["peer:1.2.3.4"]) == 1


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


# ------------------------------------------------------- error status mapping ---


def test_unknown_action_maps_to_400_not_200():
    server = _server_for_requests()
    resp = asyncio.run(server.handle_request({"action": "self_destruct"}))
    assert SwarmAPIServer.status_for(resp) == 400
    assert isinstance(resp, ApiError)
    assert resp.status_code == 400


def test_status_mapping_defaults_to_200_for_success_payloads():
    server = _server_for_requests()
    for action in ("status", "get_metrics", "list_agents", "health"):
        resp = asyncio.run(server.handle_request({"action": action}))
        assert "error" not in resp
        assert SwarmAPIServer.status_for(resp) == 200


def test_broken_internal_state_becomes_a_500_instead_of_raising():
    server = _server_for_requests()
    server.orchestrator = None
    resp = asyncio.run(server.handle_request({"action": "get_metrics"}))
    assert resp == {"error": "Internal server error"}
    assert SwarmAPIServer.status_for(resp) == 500


def test_downstream_agent_failures_map_to_502():
    server = _server_for_requests()

    async def _boom(query: str, market: str = "Ireland"):
        return {"error": "Scout failed: timeout"}

    server.orchestrator = type("Stub", (), {"run_swarm": staticmethod(_boom)})()
    resp = asyncio.run(server.handle_request({"action": "run_swarm", "query": "x"}))
    assert resp == {"error": "Scout failed: timeout"}
    assert SwarmAPIServer.status_for(resp) == DOWNSTREAM_ERROR_STATUS == 502


def test_invalid_swarm_arguments_map_to_400():
    server = _server_for_requests()
    for request in (
        {"action": "run_swarm", "query": ""},
        {"action": "run_swarm", "query": "x" * 2001},
        {"action": "run_swarm", "query": 5},
        {"action": "run_swarm", "market": "x" * 81},
        {"action": "run_swarm", "market": None},
    ):
        resp = asyncio.run(server.handle_request(request))
        assert SwarmAPIServer.status_for(resp) == 400
        assert isinstance(resp, ApiError)


def test_unexpected_exceptions_become_a_500_without_internals():
    server = _server_for_requests()

    def _boom() -> None:
        raise RuntimeError("provider key sk-live-should-not-leak")

    server._status = _boom  # type: ignore[method-assign]
    resp = asyncio.run(server.handle_request({"action": "status"}))
    assert resp == {"error": "Internal server error"}
    assert SwarmAPIServer.status_for(resp) == 500
    assert "sk-live-should-not-leak" not in json.dumps(resp)
    assert "RuntimeError" not in json.dumps(resp)


def test_status_for_is_a_pure_function_of_the_result():
    assert SwarmAPIServer.status_for({"error": "boom"}) == 400
    assert SwarmAPIServer.status_for({"error": "GTM failed: x"}) == 502
    assert SwarmAPIServer.status_for(ApiError("x", 418)) == 418
    assert SwarmAPIServer.status_for({"ok": True}) == 200


def test_request_body_limit_is_bounded():
    assert MAX_BODY_BYTES == 64 * 1024


def test_loopback_helper_only_trusts_loopback_literals():
    for host in ("127.0.0.1", "localhost", "LOCALHOST", "::1", " 127.0.0.1 "):
        assert _is_loopback(host) is True
    for host in ("0.0.0.0", "10.0.0.1", "swarm.example.com", "127.0.0.1.evil.com"):
        assert _is_loopback(host) is False


def test_api_error_is_a_plain_json_dict():
    error = ApiError("Invalid JSON body", 400)
    assert isinstance(error, dict)
    assert json.loads(json.dumps(error)) == {"error": "Invalid JSON body"}
    assert error.status_code == 400
    assert ApiError("x", 400, hint="y") == {"error": "x", "hint": "y"}
