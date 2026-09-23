"""API auth policy: fail-closed bearer check + loopback default host.

Unit-level only: no live socket is bound (AppRunner/TCPSite are faked so the
middleware built by SwarmAPIServer.start() can be exercised in isolation).
"""
import asyncio
import contextlib
import inspect
import json

import pytest
from aiohttp import web

from orchestrator.api_server import SwarmAPIServer

TOKEN = "test-token-123"


def _bare_server() -> SwarmAPIServer:
    """Instance without running __init__ (avoids building an orchestrator)."""
    return SwarmAPIServer.__new__(SwarmAPIServer)


def test_default_host_is_loopback():
    sig = inspect.signature(SwarmAPIServer.__init__)
    assert sig.parameters["host"].default == "127.0.0.1"

    async def _check():
        server = SwarmAPIServer()
        try:
            assert server.host == "127.0.0.1"
        finally:
            await server.orchestrator.router.close()

    asyncio.run(_check())


def test_authorize_fails_closed_when_token_unset(monkeypatch):
    monkeypatch.delenv("AGENTIC_API_TOKEN", raising=False)
    server = _bare_server()
    # No configured token -> every request is rejected, even with a Bearer header.
    assert server._authorize({}) == {"error": "Unauthorized"}
    assert server._authorize({"Authorization": f"Bearer {TOKEN}"}) == {
        "error": "Unauthorized"
    }


def test_authorize_accepts_only_matching_bearer(monkeypatch):
    monkeypatch.setenv("AGENTIC_API_TOKEN", TOKEN)
    server = _bare_server()
    assert server._authorize({"Authorization": f"Bearer {TOKEN}"}) is None
    assert server._authorize({"Authorization": "Bearer wrong-token"}) == {
        "error": "Unauthorized"
    }
    assert server._authorize({"Authorization": TOKEN}) == {"error": "Unauthorized"}
    assert server._authorize({}) == {"error": "Unauthorized"}


def test_auth_middleware_returns_401_without_token(monkeypatch, capsys):
    monkeypatch.delenv("AGENTIC_API_TOKEN", raising=False)

    captured = {}

    class FakeRunner:
        def __init__(self, app):
            captured["app"] = app

        async def setup(self):
            return None

    class FakeSite:
        def __init__(self, runner, host, port):
            captured["host"] = host
            captured["port"] = port

        async def start(self):
            return None

    monkeypatch.setattr(web, "AppRunner", FakeRunner)
    monkeypatch.setattr(web, "TCPSite", FakeSite)

    class FakeRequest:
        def __init__(self, headers=None):
            self.headers = headers or {}

    async def handler(request):
        return web.json_response({"ok": True})

    async def scenario():
        server = SwarmAPIServer()
        try:
            task = asyncio.create_task(server.start())
            try:
                for _ in range(100):
                    if "app" in captured:
                        break
                    if task.done():
                        exc = task.exception()
                        if exc is not None:
                            raise exc
                    await asyncio.sleep(0.01)
                else:
                    raise AssertionError("server.start() never constructed the app")

                assert captured["host"] == "127.0.0.1"

                app = captured["app"]
                assert len(app.middlewares) >= 1
                middleware = app.middlewares[0]

                # Unset token -> 401 Unauthorized.
                resp = await middleware(FakeRequest(), handler)
                assert resp.status == 401
                body = json.loads(resp.body.decode("utf-8"))
                assert body == {"error": "Unauthorized"}

                # Valid bearer token -> passes through to the handler.
                monkeypatch.setenv("AGENTIC_API_TOKEN", TOKEN)
                resp = await middleware(
                    FakeRequest({"Authorization": f"Bearer {TOKEN}"}), handler
                )
                assert resp.status == 200
            finally:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
        finally:
            await server.orchestrator.router.close()

    asyncio.run(scenario())
    out = capsys.readouterr().out
    assert "http://127.0.0.1" in out
