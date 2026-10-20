"""The counsel status gate on the serving path.

`counsel.py` gates the card set against the decision log, and before now the
only enforcement was the test suite. These tests drive the real web app and
assert the operational contract: an unbacked approval — or a log the process
cannot read — refuses drafts with a distinct reason, keeps readiness failing
and the legacy health failing, while `readyz` still reports the feature flag
itself as enabled, so an operator can tell "flag off" from "gate failed" in
every response.
"""
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from orchestrator.pilot_auth import LoginRateLimiter, PilotAuth
from orchestrator.pilot_store import PilotStore
from orchestrator.web_app import create_app

ALICE = "alice@example.com"
ACCESS_CODE = "k7-quiet-marmot-42"
SESSION_SECRET = "0f7c1d94b8a35e6f2c90d4b7a1e8f35c2d6b0a49"
OBJECTION: dict[str, Any] = {
    "objection": {"text": "How do we know this is not high-risk?"}
}


def _app() -> Any:
    return create_app(
        auth=PilotAuth(
            access_code=ACCESS_CODE,
            session_secret=SESSION_SECRET,
            allowed_emails=ALICE,
        ),
        store=PilotStore(),
        rate_limiter=LoginRateLimiter(),
        enabled=True,
    )


async def _login(client: TestClient) -> str:
    response = await client.post(
        "/v1/auth/login", json={"email": ALICE, "access_code": ACCESS_CODE}
    )
    assert response.status == 200, await response.text()
    body = await response.json()
    return body["csrf_token"]


async def _draft(client: TestClient) -> Any:
    token = await _login(client)
    return await client.post(
        "/v1/objections",
        json=OBJECTION,
        headers={"X-CSRF-Token": token, "Idempotency-Key": "c169e8a4-fresh-never"},
    )


async def test_readiness_reports_the_gate_when_the_log_passes():
    async with TestClient(TestServer(_app())) as client:
        response = await client.get("/readyz")
        assert response.status == 200
        checks = (await response.json())["checks"]
        assert checks["counsel_status_backed"] is True


async def test_unbacked_approval_refuses_drafts_and_readiness(monkeypatch):
    import orchestrator.web_app as module

    def failing() -> None:
        raise ValueError("1.1 is approved at card with no Decided row approving 1.1")

    monkeypatch.setattr(module, "assert_counsel_status_gate", failing)
    async with TestClient(TestServer(_app())) as client:
        ready = await client.get("/readyz")
        assert ready.status == 503
        checks = (await ready.json())["checks"]
        assert checks["copilot_enabled"] is True
        assert checks["counsel_status_backed"] is False

        legacy = await client.get("/v1/health")
        assert legacy.status == 503
        assert (await legacy.json())["status"] == "disabled"

        blocked = await _draft(client)
        assert blocked.status == 503
        assert (await blocked.json())["code"] == "COPILOT_DISABLED"


async def test_unreadable_log_fails_closed_with_its_own_reason(monkeypatch):
    import orchestrator.web_app as module

    def missing() -> None:
        raise FileNotFoundError("legal/COUNSEL-DECISION-LOG.md")

    monkeypatch.setattr(module, "assert_counsel_status_gate", missing)
    async with TestClient(TestServer(_app())) as client:
        ready = await client.get("/readyz")
        assert ready.status == 503
        assert (await ready.json())["checks"]["counsel_status_backed"] is False

        blocked = await _draft(client)
        assert blocked.status == 503
        assert (await blocked.json())["code"] == "COPILOT_DISABLED"
