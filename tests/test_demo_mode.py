"""Loopback demo: banner, no login, memory store, counsel gate, CSRF still on."""
import pytest
from aiohttp.test_utils import TestClient, TestServer

from orchestrator.web_app import DEMO_BANNER, STORE_KEY, create_app

OBJECTION = {"objection": {"text": "How do we know this is not high-risk?"}}


def test_demo_refuses_public_bind(monkeypatch, capsys):
    import orchestrator.web_app as module

    def boom(*args, **kwargs):
        raise AssertionError("web.run_app must not be called")

    monkeypatch.setattr(module.web, "run_app", boom)
    monkeypatch.setenv("HOST", "0.0.0.0")
    with pytest.raises(SystemExit) as exc:
        module.main(["--demo"])
    assert exc.value.code == 2
    assert "non-loopback" in capsys.readouterr().err


def test_demo_env_flag_refuses_public_bind(monkeypatch):
    import orchestrator.web_app as module

    monkeypatch.setattr(module.web, "run_app", lambda *args, **kwargs: None)
    monkeypatch.setenv("AGTM_DEMO", "1")
    monkeypatch.setenv("HOST", "0.0.0.0")
    with pytest.raises(SystemExit) as exc:
        module.main([])
    assert exc.value.code == 2


def test_demo_loopback_starts(monkeypatch):
    import orchestrator.web_app as module

    seen: dict = {}

    def fake_run(app, **kwargs):
        seen["demo"] = app[module.DEMO_MODE_KEY]
        seen["host"] = kwargs["host"]

    monkeypatch.setattr(module.web, "run_app", fake_run)
    monkeypatch.setenv("HOST", "127.0.0.1")
    module.main(["--demo"])
    assert seen == {"demo": True, "host": "127.0.0.1"}


async def test_demo_banner_session_and_csrf(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://demo-should-not-connect/db")
    app = create_app(demo=True)
    store = app[STORE_KEY]
    assert store.database_url is None
    assert store.pool is None
    async with TestClient(TestServer(app)) as client:
        page = await client.get("/")
        assert page.status == 200
        text = await page.text()
        assert 'id="demo-banner"' in text
        assert DEMO_BANNER in text
        assert "<button" not in text.split('id="demo-banner"', 1)[1].split("</p>", 1)[0]

        me = await client.get("/v1/auth/me")
        assert me.status == 200, await me.text()
        token = (await me.json())["csrf_token"]
        assert token

        blocked = await client.post("/v1/objections", json=OBJECTION)
        assert blocked.status == 403
        assert (await blocked.json())["code"] == "CSRF_INVALID"

        created = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"X-CSRF-Token": token, "Idempotency-Key": "demo-phase-0b"},
        )
        assert created.status == 202, await created.text()

        ready = await client.get("/readyz")
        assert ready.status == 200
        checks = (await ready.json())["checks"]
        assert checks["copilot_enabled"] is True
        assert checks["counsel_status_backed"] is True


async def test_demo_counsel_gate_still_blocks_drafts(monkeypatch):
    import orchestrator.web_app as module

    def failing() -> None:
        raise ValueError("unbacked approval")

    monkeypatch.setattr(module, "assert_counsel_status_gate", failing)
    app = create_app(demo=True)
    async with TestClient(TestServer(app)) as client:
        page = await client.get("/")
        assert DEMO_BANNER in await page.text()
        ready = await client.get("/readyz")
        assert ready.status == 503
        checks = (await ready.json())["checks"]
        assert checks["copilot_enabled"] is True
        assert checks["counsel_status_backed"] is False
        blocked = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"X-CSRF-Token": "not-the-token", "Idempotency-Key": "demo-gate"},
        )
        assert blocked.status == 503
        assert (await blocked.json())["code"] == "COPILOT_DISABLED"


async def test_non_demo_index_has_no_banner():
    app = create_app()
    async with TestClient(TestServer(app)) as client:
        text = await (await client.get("/")).text()
    assert "demo-banner" not in text
    assert DEMO_BANNER not in text
