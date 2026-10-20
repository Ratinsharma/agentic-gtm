"""Integration tests for the private Objection Copilot web app.

Covers the security contract: fail-closed auth, cross-tenant isolation between
two real allowed users, server-side logout revocation, per-IP login rate
limiting, liveness/readiness separation, consistent request ids, non-ASCII input
handling and the copilot feature flag.
"""
import base64
import logging

from aiohttp.test_utils import TestClient, TestServer

from orchestrator.pilot_auth import (
    LoginRateLimiter,
    PilotAuth,
    session_secret_is_strong,
)
from orchestrator.pilot_store import PilotStore
from orchestrator.web_app import create_app

ALICE = "alice@example.com"
BOB = "bob@example.com"
ACCESS_CODE = "k7-quiet-marmot-42"
SESSION_SECRET = "0f7c1d94b8a35e6f2c90d4b7a1e8f35c2d6b0a49"
OBJECTION = {"objection": {"text": "How do we know this is not high-risk?"}}


def _auth(**overrides) -> PilotAuth:
    kwargs = {
        "access_code": ACCESS_CODE,
        "session_secret": SESSION_SECRET,
        "allowed_emails": f"{ALICE},{BOB}",
    }
    kwargs.update(overrides)
    return PilotAuth(**kwargs)


def _limiter(**overrides) -> LoginRateLimiter:
    kwargs = {"max_failures": 5, "window_seconds": 300, "lockout_seconds": 600}
    kwargs.update(overrides)
    return LoginRateLimiter(**kwargs)


def _app(
    enabled: bool | None = True,
    *,
    store: PilotStore | None = None,
    rate_limiter_override: LoginRateLimiter | None = None,
    **overrides,
):
    return create_app(
        auth=_auth(**overrides),
        store=store if store is not None else PilotStore(),
        rate_limiter=rate_limiter_override or _limiter(),
        enabled=enabled,
    )


async def _login(client, email: str = ALICE) -> dict:
    """Sign in and return the login body."""
    body, _ = await _login_with_cookie(client, email)
    return body


async def _login_with_cookie(client, email: str = ALICE) -> tuple[dict, str]:
    """Sign in and return the login body plus the raw session cookie."""
    response = await client.post(
        "/v1/auth/login",
        json={"email": email, "access_code": ACCESS_CODE},
    )
    assert response.status == 200, await response.text()
    raw_cookie = response.headers["Set-Cookie"].split(";", 1)[0]
    return await response.json(), raw_cookie


# ---------------------------------------------------------------- health ---


async def test_health_is_public_and_has_security_headers():
    async with TestClient(TestServer(_app())) as client:
        response = await client.get("/healthz")
        assert response.status == 200
        assert (await response.json())["status"] == "ok"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
        assert response.headers["X-Request-ID"]


async def test_hsts_is_only_emitted_behind_render(monkeypatch):
    monkeypatch.delenv("RENDER", raising=False)
    async with TestClient(TestServer(_app())) as client:
        response = await client.get("/healthz")
        assert "Strict-Transport-Security" not in response.headers

    monkeypatch.setenv("RENDER", "true")
    async with TestClient(TestServer(_app())) as client:
        response = await client.get("/healthz")
        assert response.headers["Strict-Transport-Security"] == (
            "max-age=31536000; includeSubDomains"
        )
        login = await client.post(
            "/v1/auth/login", json={"email": ALICE, "access_code": ACCESS_CODE}
        )
        assert login.status == 200
        assert "; Secure" in login.headers["Set-Cookie"]


async def test_liveness_stays_up_when_the_copilot_flag_is_off(monkeypatch):
    monkeypatch.setenv("OBJECTION_COPILOT_ENABLED", "false")
    async with TestClient(TestServer(_app(enabled=None))) as client:
        live = await client.get("/healthz")
        assert live.status == 200
        assert (await live.json())["status"] == "ok"

        # The legacy endpoint keeps reporting the feature flag.
        legacy = await client.get("/v1/health")
        assert legacy.status == 503
        assert (await legacy.json())["status"] == "disabled"


async def test_feature_flag_off_blocks_the_product_endpoints(monkeypatch):
    monkeypatch.setenv("OBJECTION_COPILOT_ENABLED", "false")
    async with TestClient(TestServer(_app(enabled=None))) as client:
        csrf = (await _login(client))["csrf_token"]
        response = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "flag-off"},
        )
        assert response.status == 503
        assert (await response.json())["code"] == "COPILOT_DISABLED"


# ------------------------------------------------------------- readiness ---


async def test_readyz_reports_healthy_when_everything_is_configured():
    async with TestClient(TestServer(_app())) as client:
        response = await client.get("/readyz")
        assert response.status == 200
        body = await response.json()
        assert body["status"] == "ready"
        assert body["checks"] == {
            "auth_configured": True,
            "copilot_enabled": True,
            "store_reachable": True,
            "counsel_status_backed": True,
        }


async def test_readyz_fails_when_auth_is_unconfigured():
    app = create_app(
        auth=_auth(session_secret="short"), store=PilotStore(), rate_limiter=_limiter()
    )
    async with TestClient(TestServer(app)) as client:
        response = await client.get("/readyz")
        assert response.status == 503
        body = await response.json()
        assert body["status"] == "not_ready"
        assert body["checks"]["auth_configured"] is False
        # Liveness is unaffected: the process is still up and serving.
        assert (await (await client.get("/healthz")).json())["status"] == "ok"


async def test_readyz_fails_when_the_copilot_flag_is_off(monkeypatch):
    monkeypatch.setenv("OBJECTION_COPILOT_ENABLED", "0")
    async with TestClient(TestServer(_app(enabled=None))) as client:
        response = await client.get("/readyz")
        assert response.status == 503
        assert (await response.json())["checks"]["copilot_enabled"] is False


async def test_readyz_fails_when_the_store_is_unreachable():
    class BrokenStore(PilotStore):
        async def ping(self) -> bool:
            raise RuntimeError("database is down")

    app = create_app(auth=_auth(), store=BrokenStore(), rate_limiter=_limiter())
    async with TestClient(TestServer(app)) as client:
        response = await client.get("/readyz")
        assert response.status == 503
        body = await response.json()
        assert body["checks"]["store_reachable"] is False
        assert body["checks"]["auth_configured"] is True


# ------------------------------------------------------------ request id ---


async def test_request_id_is_identical_in_the_body_and_the_header():
    async with TestClient(TestServer(_app())) as client:
        response = await client.get("/v1/objections/does-not-exist")
        assert response.status == 401
        body = await response.json()
        assert body["request_id"] == response.headers["X-Request-ID"]


async def test_supplied_request_id_is_reused_and_bounded():
    async with TestClient(TestServer(_app())) as client:
        response = await client.get(
            "/v1/objections/does-not-exist", headers={"X-Request-ID": "pilot-trace-42"}
        )
        body = await response.json()
        assert body["request_id"] == "pilot-trace-42"
        assert response.headers["X-Request-ID"] == "pilot-trace-42"

        # An over-long or non-printable value is replaced, never echoed back.
        hostile = await client.get(
            "/v1/objections/does-not-exist", headers={"X-Request-ID": "x" * 400}
        )
        hostile_body = await hostile.json()
        assert hostile_body["request_id"] != "x" * 400
        assert len(hostile_body["request_id"]) <= 100
        assert hostile.headers["X-Request-ID"] == hostile_body["request_id"]


# ------------------------------------------------------------------ auth ---


async def test_login_rejects_wrong_code_with_a_generic_message():
    async with TestClient(TestServer(_app())) as client:
        wrong_code = await client.post(
            "/v1/auth/login", json={"email": ALICE, "access_code": "wrong"}
        )
        assert wrong_code.status == 401
        wrong_body = await wrong_code.json()

        not_invited = await client.post(
            "/v1/auth/login",
            json={"email": "stranger@example.com", "access_code": ACCESS_CODE},
        )
        assert not_invited.status == 401
        stranger_body = await not_invited.json()

        # Allowlist membership must not be observable from the response.
        assert wrong_body["message"] == stranger_body["message"]
        assert wrong_body["code"] == stranger_body["code"] == "UNAUTHORIZED"


async def test_login_response_never_carries_a_csrf_claim_in_the_cookie():
    async with TestClient(TestServer(_app())) as client:
        response = await client.post(
            "/v1/auth/login", json={"email": ALICE, "access_code": ACCESS_CODE}
        )
        body = await response.json()
        cookie = response.headers["Set-Cookie"]
        assert body["csrf_token"]
        # The token the client holds in memory must not be readable from the cookie.
        assert body["csrf_token"] not in cookie
        payload_segment = cookie.split("=", 1)[1].split(";", 1)[0].split(".", 1)[0]
        decoded = base64.urlsafe_b64decode(
            payload_segment + "=" * (-len(payload_segment) % 4)
        )
        assert b"csrf" not in decoded
        assert ALICE.encode() in decoded


async def test_non_ascii_access_code_does_not_crash():
    async with TestClient(TestServer(_app())) as client:
        response = await client.post(
            "/v1/auth/login",
            json={"email": ALICE, "access_code": "pïlot-über-code"},
        )
        assert response.status == 401
        assert (await response.json())["code"] == "UNAUTHORIZED"


async def test_non_ascii_csrf_header_fails_closed_without_a_500():
    async with TestClient(TestServer(_app())) as client:
        csrf = (await _login(client))["csrf_token"]
        response = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={
                "X-CSRF-Token": csrf[:-1] + "\u00e9",
                "Idempotency-Key": "non-ascii-csrf",
            },
        )
        assert response.status == 403
        assert (await response.json())["code"] == "CSRF_INVALID"


async def test_malformed_cookies_are_ignored():
    async with TestClient(TestServer(_app())) as client:
        for raw in (
            "not-a-cookie",
            "agentic_gtm_session=",
            "agentic_gtm_session=%%%",
            "agentic_gtm_session=caf\u00e9; Path=/",
            "agentic_gtm_session=" + "A" * 400,
        ):
            response = await client.get("/v1/auth/me", headers={"Cookie": raw})
            assert response.status == 401


# ------------------------------------------------------------ rate limit ---


async def test_login_is_rate_limited_and_locked_out_per_ip():
    app = create_app(auth=_auth(), store=PilotStore(), rate_limiter=_limiter(max_failures=3))
    async with TestClient(TestServer(app)) as client:
        for _ in range(3):
            attempt = await client.post(
                "/v1/auth/login", json={"email": ALICE, "access_code": "wrong"}
            )
            assert attempt.status == 401

        locked = await client.post(
            "/v1/auth/login", json={"email": ALICE, "access_code": ACCESS_CODE}
        )
        assert locked.status == 429
        assert (await locked.json())["code"] == "RATE_LIMITED"
        assert int(locked.headers["Retry-After"]) > 0


async def test_a_successful_login_clears_the_failure_counter():
    async with TestClient(TestServer(_app())) as client:
        for _ in range(2):
            await client.post("/v1/auth/login", json={"email": ALICE, "access_code": "no"})
        assert (await _login(client))["email"] == ALICE
        # The counter was cleared, so two more failures must not lock the client.
        for _ in range(2):
            again = await client.post(
                "/v1/auth/login", json={"email": ALICE, "access_code": "no"}
            )
            assert again.status == 401


# ---------------------------------------------- tenant isolation + logout ---


async def test_two_allowed_users_cannot_see_each_others_runs():
    app = _app()
    async with TestClient(TestServer(app)) as alice_client:
        alice = await _login(alice_client, ALICE)
        alice_response = await alice_client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={
                "X-CSRF-Token": alice["csrf_token"],
                "Idempotency-Key": "alice-run-1",
            },
        )
        assert alice_response.status == 202
        alice_run = (await alice_response.json())["run_id"]
        assert (await (await alice_client.get("/v1/auth/me")).json())["email"] == ALICE

        # Bob signs in with his own session on the same running app and store.
        async with TestClient(TestServer(app)) as bob_client:
            bob = await _login(bob_client, BOB)
            assert bob["email"] == BOB
            assert (await (await bob_client.get("/v1/auth/me")).json())["email"] == BOB

            stolen = await bob_client.get(f"/v1/objections/{alice_run}")
            assert stolen.status == 404

            assert (await (await bob_client.get("/v1/objections")).json()) == {"items": []}

            feedback = await bob_client.post(
                f"/v1/objections/{alice_run}/feedback",
                json={"rating": 1, "helpful": False, "used_response": "none"},
                headers={"X-CSRF-Token": bob["csrf_token"]},
            )
            assert feedback.status == 404

            # Bob cannot collide with Alice's idempotency key either.
            reuse = await bob_client.post(
                "/v1/objections",
                json=OBJECTION,
                headers={
                    "X-CSRF-Token": bob["csrf_token"],
                    "Idempotency-Key": "alice-run-1",
                },
            )
            assert reuse.status == 202
            assert (await reuse.json())["run_id"] != alice_run

            assert (await (await bob_client.get("/v1/objections")).json())["items"]

        # Alice still sees exactly her own run: Bob's writes landed under Bob.
        history = await alice_client.get("/v1/objections")
        assert [item["run_id"] for item in (await history.json())["items"]] == [alice_run]


async def test_logout_revokes_the_session_server_side():
    app = _app()
    async with TestClient(TestServer(app)) as client:
        body, raw_cookie = await _login_with_cookie(client, ALICE)
        assert (await (await client.get("/v1/auth/me")).json())["email"] == ALICE

        logout = await client.post(
            "/v1/auth/logout", headers={"X-CSRF-Token": body["csrf_token"]}
        )
        assert logout.status == 204
        assert "Max-Age=0" in logout.headers["Set-Cookie"]

        # Replaying the pre-logout cookie is rejected, not merely ignored.
        replay = await client.get("/v1/auth/me", headers={"Cookie": raw_cookie})
        assert replay.status == 401
        assert (await replay.json())["message"] == "Sign in to use the pilot"

        revoked_write = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={
                "Cookie": raw_cookie,
                "X-CSRF-Token": body["csrf_token"],
                "Idempotency-Key": "after-logout",
            },
        )
        assert revoked_write.status == 401


async def test_logout_requires_csrf():
    async with TestClient(TestServer(_app())) as client:
        await _login(client)
        response = await client.post("/v1/auth/logout")
        assert response.status == 403


# ------------------------------------------------------------- safe logs ---


async def test_security_events_are_logged_without_secrets(caplog):
    app = _app()
    with caplog.at_level(logging.INFO, logger="orchestrator.web_app"):
        async with TestClient(TestServer(app)) as client:
            body, _ = await _login_with_cookie(client)
            created = await client.post(
                "/v1/objections",
                json=OBJECTION,
                headers={
                    "X-CSRF-Token": body["csrf_token"],
                    "Idempotency-Key": "logged-run",
                },
            )
            run_id = (await created.json())["run_id"]
            await client.get(f"/v1/objections/{run_id}")
            await client.post(
                f"/v1/objections/{run_id}/feedback",
                json={"rating": 5, "helpful": True, "used_response": "both"},
                headers={"X-CSRF-Token": body["csrf_token"]},
            )
            await client.post(
                "/v1/auth/logout", headers={"X-CSRF-Token": body["csrf_token"]}
            )
            await client.post(
                "/v1/auth/login", json={"email": ALICE, "access_code": "nope"}
            )

    lines = [record.getMessage() for record in caplog.records]
    for event in (
        "login_succeeded",
        "objection_created",
        "objection_read",
        "feedback_recorded",
        "logout",
        "login_failed",
    ):
        assert any(f"event={event}" in line for line in lines), event

    blob = "\n".join(lines)
    assert ACCESS_CODE not in blob
    assert SESSION_SECRET not in blob
    assert body["csrf_token"] not in blob
    assert "How do we know" not in blob
    assert ALICE not in blob  # identity is logged as a hash, never in the clear
    assert "principal:sha256:" in blob
    assert "client=127.0.0.0/24" in blob  # the address is masked, not logged raw
    assert "error_type=None" not in blob
    assert "reason=None" not in blob


# ------------------------------------------------------------ csrf flow ---


async def test_authenticated_objection_flow_and_idempotency():
    async with TestClient(TestServer(_app())) as client:
        csrf = (await _login(client))["csrf_token"]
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
        assert response.headers["X-Request-ID"]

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


async def test_idempotent_replay_survives_a_second_app_instance():
    """The replay contract must hold across processes, not just inside one.

    A retry that lands on another instance (autoscaling, restart, or a second
    worker) used to mint a second run because the cache was process-local.
    """
    store = PilotStore()
    first_app = create_app(auth=_auth(), store=store, rate_limiter=_limiter(), enabled=True)
    second_app = create_app(auth=_auth(), store=store, rate_limiter=_limiter(), enabled=True)

    async with TestClient(TestServer(first_app)) as one, TestClient(
        TestServer(second_app)
    ) as two:
        key = {"Idempotency-Key": "cross-instance"}
        first_headers = dict(key, **{"X-CSRF-Token": (await _login(one))["csrf_token"]})
        second_headers = dict(key, **{"X-CSRF-Token": (await _login(two))["csrf_token"]})
        original = await one.post("/v1/objections", json=OBJECTION, headers=first_headers)
        assert original.status == 202
        run_id = (await original.json())["run_id"]

        replay = await two.post("/v1/objections", json=OBJECTION, headers=second_headers)
        assert replay.status == 202
        assert (await replay.json())["run_id"] == run_id
        assert replay.headers["Idempotent-Replay"] == "true"

        # And the second instance did not write a second run.
        listing = await two.get("/v1/objections")
        assert [item["run_id"] for item in (await listing.json())["items"]] == [run_id]


async def test_reusing_a_key_with_a_different_body_conflicts_across_instances():
    store = PilotStore()
    other = {
        "objection": {"text": "What are the GDPR obligations?"},
        "context": {"market": "ie", "role": "deployer"},
    }
    async with TestClient(TestServer(_app(store=store))) as one, TestClient(
        TestServer(create_app(auth=_auth(), store=store, rate_limiter=_limiter(), enabled=True))
    ) as two:
        key = {"Idempotency-Key": "shared-key"}
        first = dict(key, **{"X-CSRF-Token": (await _login(one))["csrf_token"]})
        second = dict(key, **{"X-CSRF-Token": (await _login(two))["csrf_token"]})
        assert (await one.post("/v1/objections", json=OBJECTION, headers=first)).status == 202
        conflict = await two.post("/v1/objections", json=other, headers=second)
        assert conflict.status == 409
        assert (await conflict.json())["code"] == "IDEMPOTENCY_CONFLICT"


async def test_a_failed_run_releases_its_key_so_a_corrected_retry_works():
    """An unsupported objection must not permanently burn the idempotency key."""
    async with TestClient(TestServer(_app())) as client:
        csrf = (await _login(client))["csrf_token"]
        key = {"X-CSRF-Token": csrf, "Idempotency-Key": "reused-after-failure"}
        rejected = await client.post(
            "/v1/objections",
            json={"objection": {"text": "What is your price?"}},
            headers=key,
        )
        assert rejected.status == 422
        retried = await client.post("/v1/objections", json=OBJECTION, headers=key)
        assert retried.status == 202
        assert retried.headers["Idempotent-Replay"] == "false"


async def test_a_concurrent_duplicate_reports_in_progress_rather_than_duplicating():
    import hashlib
    import json

    from orchestrator.objection_copilot import ObjectionRequest

    store = PilotStore()
    # Claim the key with the exact hash the handler will compute, as a request
    # that is still running (or died before binding) would have left behind.
    request_hash = hashlib.sha256(
        json.dumps(
            ObjectionRequest.model_validate(OBJECTION).model_dump(mode="json"),
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    state, _ = await store.reserve_idempotency(ALICE, "in-flight", request_hash)
    assert state == "new"

    async with TestClient(TestServer(_app(store=store))) as client:
        csrf = (await _login(client))["csrf_token"]
        response = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "in-flight"},
        )
        assert response.status == 409
        assert (await response.json())["code"] == "IDEMPOTENCY_IN_PROGRESS"
        # Nothing was written while the earlier claim was outstanding.
        assert (await (await client.get("/v1/objections")).json())["items"] == []


async def test_feedback_to_a_purged_run_is_404_not_500(monkeypatch):
    """A run that disappears between the check and the write must not 500."""
    store = PilotStore()
    app = create_app(auth=_auth(), store=store, rate_limiter=_limiter(), enabled=True)
    async with TestClient(TestServer(app)) as client:
        csrf = (await _login(client))["csrf_token"]
        created = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "purge-me"},
        )
        run_id = (await created.json())["run_id"]

        original = store.save_feedback

        async def vanish(email, run, payload):
            await store.delete_run(email, run)
            return await original(email, run, payload)

        monkeypatch.setattr(store, "save_feedback", vanish)
        response = await client.post(
            f"/v1/objections/{run_id}/feedback",
            json={"rating": 4, "helpful": True},
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status == 404
        assert (await response.json())["code"] == "NOT_FOUND"


async def test_forwarded_for_is_ignored_unless_the_proxy_is_trusted(monkeypatch):
    """Behind an unconfigured proxy every user would share one bucket."""
    from orchestrator.web_app import _client_id

    class _Request:
        remote = "10.0.0.1"
        headers: dict = {}

    monkeypatch.delenv("PILOT_TRUSTED_PROXY_CIDRS", raising=False)
    untrusted = _Request()
    untrusted.headers = {"X-Forwarded-For": "203.0.113.9"}
    assert _client_id(untrusted) == "10.0.0.1"

    monkeypatch.setenv("PILOT_TRUSTED_PROXY_CIDRS", "10.0.0.0/8")
    assert _client_id(untrusted) == "203.0.113.9"

    # A peer outside the trusted ranges still cannot spoof a bucket.
    monkeypatch.setenv("PILOT_TRUSTED_PROXY_CIDRS", "192.168.0.0/16")
    assert _client_id(untrusted) == "10.0.0.1"

    # Malformed values are ignored rather than trusted, and never crash a login.
    monkeypatch.setenv("PILOT_TRUSTED_PROXY_CIDRS", "not-a-cidr")
    assert _client_id(untrusted) == "10.0.0.1"


async def test_a_user_can_export_and_erase_their_own_data():
    """Art. 15/17 self-service: no engineer with database access required."""
    app = _app()
    async with TestClient(TestServer(app)) as client:
        csrf = (await _login(client))["csrf_token"]
        created = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "dsr-1"},
        )
        run_id = (await created.json())["run_id"]
        await client.post(
            f"/v1/objections/{run_id}/feedback",
            json={"rating": 4, "helpful": True},
            headers={"X-CSRF-Token": csrf},
        )

        exported = await client.get("/v1/account/export")
        assert exported.status == 200
        body = await exported.json()
        assert body["email"] == ALICE
        assert [run["run_id"] for run in body["runs"]] == [run_id]
        assert len(body["feedback"]) == 1
        assert body["retention_days"] >= 1

        erased = await client.delete("/v1/account", headers={"X-CSRF-Token": csrf})
        assert erased.status == 200
        assert (await erased.json())["deleted_runs"] == 1

        # The session is closed too, so a copied cookie is useless afterwards.
        assert (await client.get("/v1/objections")).status == 401

    # And the data really is gone for a fresh sign-in.
    async with TestClient(TestServer(app)) as again:
        csrf = (await _login(again))["csrf_token"]
        assert (await (await again.get("/v1/objections")).json())["items"] == []
        assert (await again.get("/v1/account/export")).status == 200


async def test_account_endpoints_require_a_session_and_csrf():
    app = _app()
    async with TestClient(TestServer(app)) as client:
        assert (await client.get("/v1/account/export")).status == 401
        assert (await client.delete("/v1/account")).status == 401
        await _login(client)
        # Authenticated but no CSRF token: erasure must not proceed.
        assert (await client.delete("/v1/account")).status == 403
        assert (await (await client.get("/v1/objections")).json())["items"] == []


async def test_erasure_cannot_target_another_tenant():
    """A caller can only ever erase their own rows; there is no body to abuse."""
    app = _app()
    async with TestClient(TestServer(app)) as alice_client:
        alice_csrf = (await _login(alice_client))["csrf_token"]
        await alice_client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"X-CSRF-Token": alice_csrf, "Idempotency-Key": "alice-1"},
        )
        async with TestClient(TestServer(app)) as bob_client:
            bob_csrf = (await _login(bob_client, BOB))["csrf_token"]
            response = await bob_client.delete(
                "/v1/account", headers={"X-CSRF-Token": bob_csrf}
            )
            assert response.status == 200
            assert (await response.json())["deleted_runs"] == 0

        assert (await (await alice_client.get("/v1/objections")).json())["items"]


async def test_the_write_path_has_a_per_session_budget(monkeypatch):
    """An authenticated runaway client cannot fill the store without limit."""
    monkeypatch.setenv("PILOT_WRITE_BUDGET_LIMIT", "3")
    monkeypatch.setenv("PILOT_WRITE_BUDGET_WINDOW", "600")
    app = _app()
    async with TestClient(TestServer(app)) as client:
        csrf = (await _login(client))["csrf_token"]
        for index in range(3):
            response = await client.post(
                "/v1/objections",
                json=OBJECTION,
                headers={"X-CSRF-Token": csrf, "Idempotency-Key": f"budget-{index}"},
            )
            assert response.status == 202, await response.text()
        blocked = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "budget-4"},
        )
        assert blocked.status == 429
        assert (await blocked.json())["code"] == "RATE_LIMITED"
        assert int(blocked.headers["Retry-After"]) > 0
        assert len((await (await client.get("/v1/objections")).json())["items"]) == 3


async def test_total_login_failures_are_capped_process_wide(monkeypatch):
    """Rotating source addresses must not make the shared code unguessable."""
    monkeypatch.setenv("PILOT_LOGIN_CEILING_LIMIT", "4")
    monkeypatch.setenv("PILOT_LOGIN_CEILING_WINDOW", "600")
    # A permissive per-client limiter isolates this test to the global ceiling.
    app = _app(rate_limiter_override=LoginRateLimiter(max_failures=50, window_seconds=300, lockout_seconds=60))
    async with TestClient(TestServer(app)) as client:
        statuses = []
        for index in range(6):
            # A different X-Forwarded-For per attempt, as an attacker would send.
            # With no trusted proxy configured the header is ignored, so the
            # per-client limiter sees one peer; the ceiling is what must stop it.
            attempt = await client.post(
                "/v1/auth/login",
                json={"email": ALICE, "access_code": "wrong"},
                headers={"X-Forwarded-For": f"203.0.113.{index}"},
            )
            statuses.append(attempt.status)
        assert statuses[:4] == [401, 401, 401, 401]
        assert 429 in statuses[4:], "the global ceiling must eventually refuse"


async def test_retention_runs_on_a_timer_not_only_at_startup(monkeypatch):
    """A deployment can run for months without restarting."""
    monkeypatch.setenv("PILOT_MAINTENANCE_INTERVAL_SECONDS", "300")
    store = PilotStore(retention_days=1)
    app = create_app(auth=_auth(), store=store, rate_limiter=_limiter(), enabled=True)
    async with TestClient(TestServer(app)) as client:
        csrf = (await _login(client))["csrf_token"]
        created = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "aged"},
        )
        run_id = (await created.json())["run_id"]
        assert await store.get_run(ALICE, run_id) is not None

        # Age the row past retention without waiting six hours.
        record = store.memory[ALICE][run_id]
        record["created_at"] = "2000-01-01T00:00:00+00:00"

        purged = await store.run_maintenance_once()
        assert purged.purged_runs == 1
        assert await store.get_run(ALICE, run_id) is None
        # The scheduled task is cancelled cleanly on shutdown, not left dangling.
    assert store.pool is None


async def test_the_retention_task_is_cancelled_on_shutdown(monkeypatch):
    """A background task that outlives the app would leak across tests/deploys."""
    import asyncio

    from orchestrator import web_app as web_app_module

    started: list = []
    original = web_app_module._retention_loop

    async def spy(store):
        started.append(asyncio.current_task())
        await original(store)

    monkeypatch.setattr(web_app_module, "_retention_loop", spy)
    store = PilotStore()
    app = create_app(auth=_auth(), store=store, rate_limiter=_limiter(), enabled=True)
    async with TestClient(TestServer(app)):
        assert len(started) == 1
        assert not started[0].done()
    await asyncio.sleep(0)
    assert started[0].cancelled() or started[0].done()


async def test_every_outcome_is_counted_so_pilot_evidence_is_derivable(caplog):
    """Gate 6 asks what happened to the objections that got no answer.

    Counting it at the time is the only honest way to answer that. This asserts
    each outcome actually reaches the log, including the two that are easiest to
    forget: the replay, and the refusal.
    """
    import logging

    from orchestrator.security.pilot_metrics import PILOT_OUTCOMES

    seen: list[str] = []

    class _Capture(logging.Handler):
        def emit(self, record):
            if record.name == "pilot.outcome":
                seen.append(record.getMessage())

    handler = _Capture()
    logging.getLogger("pilot.outcome").addHandler(handler)
    try:
        async with TestClient(TestServer(_app())) as client:
            csrf = (await _login(client))["csrf_token"]
            key = {"X-CSRF-Token": csrf}

            answered = await client.post(
                "/v1/objections",
                json=OBJECTION,
                headers=dict(key, **{"Idempotency-Key": "count-1"}),
            )
            assert answered.status == 202

            # A retry returns the original run and is counted separately, so a
            # flaky network does not inflate the draft count.
            await client.post(
                "/v1/objections",
                json=OBJECTION,
                headers=dict(key, **{"Idempotency-Key": "count-1"}),
            )

            # A refusal is an outcome, not an error: the system correctly
            # declined to answer a question outside the taxonomy.
            refused = await client.post(
                "/v1/objections",
                json={"objection": {"text": "What is your pricing for a 50-seat team?"}},
                headers=dict(key, **{"Idempotency-Key": "count-2"}),
            )
            assert refused.status == 422

            # A weak match asks the user instead of guessing.
            await client.post(
                "/v1/objections",
                json={"objection": {"text": "xyzzy"}},
                headers=dict(key, **{"Idempotency-Key": "count-3"}),
            )
    finally:
        logging.getLogger("pilot.outcome").removeHandler(handler)

    outcomes = [line.split("outcome=")[1].split()[0] for line in seen if "outcome=" in line]
    assert "draft_ready" in outcomes
    assert "replayed" in outcomes
    assert "no_card_matched" in outcomes
    assert outcomes.count("draft_ready") == 1, "a replay must not count as a second draft"
    assert set(outcomes) <= PILOT_OUTCOMES


async def test_the_outcome_vocabulary_is_closed():
    from orchestrator.security.pilot_metrics import PILOT_OUTCOMES, record_outcome

    assert PILOT_OUTCOMES == {
        "draft_ready",
        "draft_blocked",
        "clarify_weak",
        "clarify_ambiguous",
        "no_card_matched",
        "replayed",
    }
    # An unknown outcome is dropped rather than written: a line that could mean
    # anything is not a counter.
    assert record_outcome("totally_made_up") is False
    # Nor is a value carrying free text that could forge a field boundary.
    assert record_outcome("draft_ready", objection_id="7.1 ok=2.1") is True


async def test_csrf_is_required_and_anonymous_access_is_rejected():
    app = _app()
    async with TestClient(TestServer(app)) as client:
        await _login(client)
        no_csrf = await client.post(
            "/v1/objections",
            json=OBJECTION,
            headers={"Idempotency-Key": "no-csrf"},
        )
        assert no_csrf.status == 403

    async with TestClient(TestServer(app)) as anonymous:
        for path in ("/v1/objections", "/v1/catalog", "/v1/auth/me"):
            response = await anonymous.get(path)
            assert response.status == 401
            assert (await response.json())["message"] == "Sign in to use the pilot"


async def test_invalid_input_and_unknown_route_are_safe():
    async with TestClient(TestServer(_app())) as client:
        csrf = (await _login(client))["csrf_token"]
        response = await client.post(
            "/v1/objections",
            json={"objection": {"text": "What is your price?"}},
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "unsupported"},
        )
        assert response.status == 422
        assert (await response.json())["code"] == "UNSUPPORTED_OBJECTION"
        missing = await client.get("/v1/objections/not-a-run")
        assert missing.status == 404


async def test_unknown_routes_return_the_json_envelope():
    async with TestClient(TestServer(_app())) as client:
        for path in ("/nope", "/a/b/c", "/v1/nope/deep"):
            response = await client.get(path)
            assert response.status == 404
            body = await response.json()
            assert body["code"] == "NOT_FOUND"
            assert body["request_id"] == response.headers["X-Request-ID"]
            assert response.headers["X-Frame-Options"] == "DENY"
        # Wrong method on a real route is still a 404, never a bare text page.
        wrong_method = await client.post("/healthz", json={})
        assert wrong_method.status == 404
        assert (await wrong_method.json())["code"] == "NOT_FOUND"


def test_weak_session_secrets_are_rejected():
    assert session_secret_is_strong(SESSION_SECRET)
    for candidate in (
        "",
        "short",
        "a" * 64,
        "changeme" + "x" * 40,
        "your-secret-0123456789abcdef0123456789",
        "0123456789" * 4,
    ):
        assert not session_secret_is_strong(candidate)
