"""Integration tests for the private Objection Copilot web app."""
from aiohttp.test_utils import TestClient, TestServer

from orchestrator.pilot_auth import PilotAuth
from orchestrator.pilot_store import PilotStore
from orchestrator.web_app import create_app


def _client():
    auth = PilotAuth(
        access_code="pilot-code",
        session_secret="test-session-secret",
        allowed_emails="ae@example.com",
    )
    return create_app(auth=auth, store=PilotStore())


async def _login(client):
    response = await client.post(
        "/v1/auth/login",
        json={"email": "ae@example.com", "access_code": "pilot-code"},
    )
    assert response.status == 200
    body = await response.json()
    return body["csrf_token"]


async def test_health_is_public_and_has_security_headers():
    app = _client()
    async with TestClient(TestServer(app)) as client:
        response = await client.get("/healthz")
        assert response.status == 200
        assert (await response.json())["status"] == "ok"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]


async def test_login_rejects_wrong_code():
    app = _client()
    async with TestClient(TestServer(app)) as client:
        response = await client.post(
            "/v1/auth/login",
            json={"email": "ae@example.com", "access_code": "wrong"},
        )
        assert response.status == 401


async def test_authenticated_objection_flow_and_idempotency():
    app = _client()
    async with TestClient(TestServer(app)) as client:
        csrf = await _login(client)
        payload = {
            "objection": {"text": "How do we know this is not high-risk?"},
            "context": {"market": "ie", "role": "deployer"},
        }
        headers = {"X-CSRF-Token": csrf, "Idempotency-Key": "run-1"}
        response = await client.post("/v1/objections", json=payload, headers=headers)
        assert response.status == 202
        first = await response.json()
        assert first["classification"]["objection_id"] == "2.1"
        assert response.headers["Idempotent-Replay"] == "false"

        replay = await client.post("/v1/objections", json=payload, headers=headers)
        assert replay.status == 202
        assert (await replay.json())["run_id"] == first["run_id"]
        assert replay.headers["Idempotent-Replay"] == "true"

        changed = dict(payload)
        changed["objection"] = {"text": "What are the GDPR obligations?"}
        conflict = await client.post("/v1/objections", json=changed, headers=headers)
        assert conflict.status == 409
        assert (await conflict.json())["code"] == "IDEMPOTENCY_CONFLICT"

        history = await client.get("/v1/objections")
        assert history.status == 200
        assert len((await history.json())["items"]) == 1

        feedback = await client.post(
            f"/v1/objections/{first['run_id']}/feedback",
            json={"rating": 4, "helpful": True, "comment": "Useful framing."},
            headers={"X-CSRF-Token": csrf},
        )
        assert feedback.status == 201


async def test_csrf_and_tenant_isolation_are_enforced():
    app = _client()
    async with TestClient(TestServer(app)) as client:
        csrf = await _login(client)
        no_csrf = await client.post(
            "/v1/objections",
            json={"objection": {"text": "How do we know this is not high-risk?"}},
            headers={"Idempotency-Key": "no-csrf"},
        )
        assert no_csrf.status == 403

        first = await client.post(
            "/v1/objections",
            json={"objection": {"text": "How do we know this is not high-risk?"}},
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "tenant-1"},
        )
        run_id = (await first.json())["run_id"]
        await client.post("/v1/auth/logout", headers={"X-CSRF-Token": csrf})
        second = await client.post(
            "/v1/auth/login",
            json={"email": "other@example.com", "access_code": "pilot-code"},
        )
        assert second.status == 401
        other = await client.get(f"/v1/objections/{run_id}")
        assert other.status == 401


async def test_invalid_input_and_unknown_route_are_safe():
    app = _client()
    async with TestClient(TestServer(app)) as client:
        csrf = await _login(client)
        response = await client.post(
            "/v1/objections",
            json={"objection": {"text": "What is your price?"}},
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "unsupported"},
        )
        assert response.status == 422
        assert (await response.json())["code"] == "UNSUPPORTED_OBJECTION"
        missing = await client.get("/v1/objections/not-a-run")
        assert missing.status == 404
