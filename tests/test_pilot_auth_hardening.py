"""Fail-closed hardening tests for orchestrator.pilot_auth.

Covers the forgery, allowlist, entropy, revocation, rate-limit and non-ASCII
properties that the web app depends on. No HTTP layer here: these are the
primitives the HTTP layer is built from.
"""
import base64
import hashlib
import hmac
import json
import os
import time

import pytest

from orchestrator.pilot_auth import (
    MAX_REVOCATIONS,
    MIN_ACCESS_CODE_LENGTH,
    MIN_SESSION_SECRET_DISTINCT_CHARS,
    MIN_SESSION_SECRET_LENGTH,
    REASON_INVALID_CREDENTIALS,
    REASON_INVALID_EMAIL,
    REASON_NOT_ON_ALLOWLIST,
    REASON_UNCONFIGURED,
    SESSION_COOKIE,
    SESSION_PAYLOAD_VERSION,
    SESSION_TTL_SECONDS,
    LoginRateLimiter,
    PilotAuth,
    RevocationSet,
    Session,
    access_code_is_strong,
    constant_time_equals,
    env_int,
    pilot_mode,
    secure_cookies,
    session_secret_is_strong,
)

STRONG_SECRET = "b7f2c1a9e4d6038fa15c9e27b4d8f3a60c2e5b791"
STRONG_CODE = "k7-quiet-marmot-42"
ALICE = "alice@example.com"
BOB = "bob@example.com"

_ENV_KEYS = (
    "PILOT_ACCESS_CODE",
    "SESSION_SECRET",
    "PILOT_EMAILS",
    "RENDER",
    "PILOT_ALLOWLIST_REQUIRED",
    "PILOT_ENV",
    "APP_ENV",
    "ENVIRONMENT",
    "ENV",
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    for key in (
        "PILOT_LOGIN_MAX_FAILURES",
        "PILOT_LOGIN_WINDOW_SECONDS",
        "PILOT_LOGIN_LOCKOUT_SECONDS",
        "PILOT_LOGIN_MAX_TRACKED_CLIENTS",
    ):
        monkeypatch.delenv(key, raising=False)


def _auth(**overrides) -> PilotAuth:
    kwargs = {
        "access_code": STRONG_CODE,
        "session_secret": STRONG_SECRET,
        "allowed_emails": f"{ALICE},{BOB}",
    }
    kwargs.update(overrides)
    return PilotAuth(**kwargs)


def _cookie_value(auth: PilotAuth, session: Session) -> str:
    header = auth.cookie_header(session)
    assert header is not None
    return header.split(";", 1)[0].split("=", 1)[1]


def _login(auth: PilotAuth, email: str = ALICE) -> Session:
    session, failure = auth.login(email, STRONG_CODE)
    assert failure is None, failure
    assert session is not None
    return session


# ------------------------------------------------- entropy + fail closed ---


def test_strong_secret_and_code_pass_the_gates():
    assert session_secret_is_strong(STRONG_SECRET)
    assert access_code_is_strong(STRONG_CODE)
    assert MIN_SESSION_SECRET_LENGTH == 32
    assert MIN_SESSION_SECRET_DISTINCT_CHARS == 12
    assert MIN_ACCESS_CODE_LENGTH >= 12


@pytest.mark.parametrize(
    "code",
    [
        "",
        "short",
        "password",
        "Password123!",
        "changeme-please-now",
        "12345678",
        "aaaaaaaaaaaa",
        "your-secret-code-here",
        "example-access-code-01",
    ],
)
def test_weak_access_codes_are_rejected(code):
    """The shared invite code is the weakest link, so it gets a real gate.

    Per-client login throttling can be sidestepped by rotating source
    addresses, so a code that merely clears a length bar can be ground down.
    """
    assert not access_code_is_strong(code)


@pytest.mark.parametrize(
    "secret",
    [
        "",
        "tooshort",
        "a" * 200,
        "0123456789" * 8,
        "changeme-changeme-changeme-changeme-1234",
        "your-secret-here-0123456789abcdef",
        "example-secret-0123456789abcdef0123",
        "session-secret-0123456789abcdefghij",
    ],
)
def test_weak_secrets_are_rejected(secret):
    assert not session_secret_is_strong(secret)


def test_non_string_secrets_are_rejected():
    assert not session_secret_is_strong(None)
    assert not session_secret_is_strong(12345678)  # type: ignore[arg-type]
    assert not access_code_is_strong(None)
    assert not access_code_is_strong("")


def test_unconfigured_pilot_reports_its_problems():
    auth = PilotAuth(access_code="", session_secret="", allowed_emails="", require_allowlist=True)
    assert not auth.configured()
    assert "access_code_missing_or_weak" in auth.problems()
    assert "session_secret_missing_or_weak" in auth.problems()
    assert "allowlist_missing" in auth.problems()


def test_session_verification_fails_closed_when_auth_is_unconfigured():
    # A cookie signed by a strong key must stop being accepted the moment the
    # pilot is unconfigured.
    strong = _auth()
    session = _login(strong)
    cookie = _cookie_value(strong, session)
    assert strong.session_from_cookie(f"{SESSION_COOKIE}={cookie}") is not None

    for broken in (
        PilotAuth(access_code=STRONG_CODE, session_secret="", allowed_emails=ALICE),
        PilotAuth(access_code="", session_secret=STRONG_SECRET, allowed_emails=ALICE),
        PilotAuth(
            access_code=STRONG_CODE,
            session_secret=STRONG_SECRET,
            allowed_emails="",
            require_allowlist=True,
        ),
    ):
        assert not broken.configured()
        assert broken.session_from_cookie(f"{SESSION_COOKIE}={cookie}") is None


def test_empty_or_missing_session_secret_forgery_is_rejected():
    """An HMAC keyed with an empty/short secret must never verify."""
    for secret in ("", "short"):
        forger = PilotAuth(
            access_code=STRONG_CODE, session_secret=secret, allowed_emails=ALICE
        )
        payload = json.dumps(
            {
                "v": 1,
                "email": ALICE,
                "sid": "AAAAAAAAAAAAAAAAAAAA",
                "iat": int(time.time()),
                "exp": int(time.time()) + 3600,
            },
            separators=(",", ":"),
        ).encode("utf-8")
        encoded = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
        for signature in ("", "x", "AAAAAAAAAAAAAAAAAAAAAAAAAAA"):
            token = f"{encoded}.{signature}"
            assert forger.session_from_cookie(f"{SESSION_COOKIE}={token}") is None
        # Even a correctly keyed signature over a guessed payload is only
        # accepted when the pilot is actually configured.
        assert forger.cookie_header(
            Session(email=ALICE, session_id="AAAAAAAAAAAAAAAAAAAA", issued_at=0, expires_at=1)
        ) is None


def test_replayed_signature_over_a_tampered_payload_is_rejected():
    auth = _auth()
    session = _login(auth)
    cookie = _cookie_value(auth, session)
    encoded, signature = cookie.split(".", 1)
    # Swap in another user's payload while keeping Alice's signature.
    other_payload = json.dumps(
        {
            "v": 1,
            "email": BOB,
            "sid": "BBBBBBBBBBBBBBBBBBBBBB",
            "iat": int(time.time()),
            "exp": int(time.time()) + 3600,
        },
        separators=(",", ":"),
    ).encode("utf-8")
    other = base64.urlsafe_b64encode(other_payload).decode("ascii").rstrip("=")
    assert auth.session_from_cookie(f"{SESSION_COOKIE}={other}.{signature}") is None
    assert auth.session_from_cookie(f"{SESSION_COOKIE}={encoded}.{signature}") is not None


def test_expired_sessions_are_rejected():
    clock = {"now": 1_000_000.0}
    auth = _auth(clock=lambda: clock["now"])
    session = _login(auth)
    cookie = f"{SESSION_COOKIE}={_cookie_value(auth, session)}"
    assert auth.session_from_cookie(cookie) is not None

    clock["now"] += SESSION_TTL_SECONDS + 1
    assert auth.session_from_cookie(cookie) is None


def test_unknown_payload_versions_are_rejected_even_when_signed():
    auth = _auth()
    now = int(time.time())
    payload = json.dumps(
        {
            "v": SESSION_PAYLOAD_VERSION + 1,
            "email": ALICE,
            "sid": "AAAAAAAAAAAAAAAAAAAA",
            "iat": now,
            "exp": now + 3600,
        },
        separators=(",", ":"),
    ).encode("utf-8")
    signature = hmac.new(STRONG_SECRET.encode("utf-8"), payload, hashlib.sha256).digest()
    token = (
        base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
        + "."
        + base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")
    )
    assert auth.session_from_cookie(f"{SESSION_COOKIE}={token}") is None


def test_payloads_with_a_malformed_session_id_are_rejected():
    auth = _auth()
    now = int(time.time())

    def _token(**overrides) -> str:
        data = {
            "v": SESSION_PAYLOAD_VERSION,
            "email": ALICE,
            "sid": "A" * 20,
            "iat": now,
            "exp": now + 3600,
        }
        data.update(overrides)
        payload = json.dumps(data, separators=(",", ":")).encode("utf-8")
        signature = hmac.new(
            STRONG_SECRET.encode("utf-8"), payload, hashlib.sha256
        ).digest()
        return (
            base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
            + "."
            + base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")
        )

    assert auth.session_from_cookie(f"{SESSION_COOKIE}={_token()}")
    for bad in (
        _token(sid="short"),
        _token(sid="A" * 20 + "!"),
        _token(sid="é" * 20),
        _token(email=""),
        _token(email=None),
        _token(exp="not-a-number"),
        _token(exp=[]),
        _token(v="1"),
        _token(v=2),
    ):
        assert auth.session_from_cookie(f"{SESSION_COOKIE}={bad}") is None


def test_cookie_payload_carries_no_csrf_token():
    auth = _auth()
    session = _login(auth)
    token = _cookie_value(auth, session)
    encoded, signature = token.split(".", 1)
    payload = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    data = json.loads(payload)
    assert set(data) == {"v", "email", "sid", "iat", "exp"}
    assert auth.csrf_token(session) not in payload.decode("utf-8")
    # The signature covers exactly the payload that is transmitted.
    expected = hmac.new(
        STRONG_SECRET.encode("utf-8"), payload, hashlib.sha256
    ).digest()
    assert signature == base64.urlsafe_b64encode(expected).decode("ascii").rstrip("=")


def test_login_rejects_when_the_allowlist_is_empty_in_pilot_mode():
    auth = _auth(allowed_emails="", require_allowlist=True)
    assert not auth.configured()
    session, reason = auth.login(ALICE, STRONG_CODE)
    assert session is None
    assert reason == REASON_UNCONFIGURED


def test_allowlist_is_not_a_bypass_when_emails_are_blank_entries():
    auth = _auth(allowed_emails="  ,  ,")
    assert auth.allowed_emails == frozenset()
    # Outside pilot mode an empty allowlist stays an open dev gate...
    session, reason = auth.login(ALICE, STRONG_CODE)
    assert session is not None and reason is None
    # ... but the access code is still required.
    assert auth.login(ALICE, "wrong-code")[0] is None


def test_allowlist_membership_failure_is_distinguishable_internally_only():
    auth = _auth()
    assert auth.login(ALICE, STRONG_CODE)[1] is None
    assert auth.login("stranger@example.com", STRONG_CODE)[1] == REASON_NOT_ON_ALLOWLIST
    assert auth.login(ALICE, "wrong-code")[1] == REASON_INVALID_CREDENTIALS
    assert auth.login("not-an-email", STRONG_CODE)[1] == REASON_INVALID_EMAIL
    assert auth.login("", STRONG_CODE)[1] == REASON_INVALID_EMAIL


def test_pilot_mode_detection(monkeypatch):
    assert pilot_mode() is False
    monkeypatch.setenv("RENDER", "true")
    assert pilot_mode() is True
    monkeypatch.delenv("RENDER")
    monkeypatch.setenv("APP_ENV", "production")
    assert pilot_mode() is True
    monkeypatch.setenv("APP_ENV", "local")
    assert pilot_mode() is False
    monkeypatch.setenv("PILOT_ALLOWLIST_REQUIRED", "0")
    assert pilot_mode() is False
    monkeypatch.setenv("PILOT_ALLOWLIST_REQUIRED", "yes")
    assert pilot_mode() is True


def test_pilot_mode_uses_the_environment_by_default(monkeypatch):
    monkeypatch.setenv("RENDER", "1")
    monkeypatch.setenv("SESSION_SECRET", "too-short")
    monkeypatch.setenv("PILOT_EMAILS", "")
    auth = PilotAuth()
    assert auth.require_allowlist is True
    assert "allowlist_missing" in auth.problems()
    assert not auth.configured()


def test_secure_cookies_follow_the_render_flag(monkeypatch):
    assert secure_cookies() is False
    monkeypatch.setenv("RENDER", "false")
    assert secure_cookies() is False

    monkeypatch.setenv("RENDER", "TRUE")
    assert secure_cookies() is True
    auth = _auth()
    session = _login(auth)
    header = auth.cookie_header(session)
    assert header is not None and header.endswith("; Secure")
    assert auth.clear_cookie_header().endswith("; Secure")


def test_secure_cookies_default_on_for_a_pilot_environment(monkeypatch):
    """A non-Render pilot must not serve its session cookie over plaintext.

    Depending on one platform-specific variable meant a Docker or Fly
    deployment silently lost `Secure` and HSTS.
    """
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("PILOT_SECURE_COOKIES", raising=False)
    monkeypatch.setenv("PILOT_ENV", "production")
    assert secure_cookies() is True

    # An explicit override still wins, which is what local http development
    # needs, and it can be used to force the control on as well.
    monkeypatch.setenv("PILOT_SECURE_COOKIES", "false")
    assert secure_cookies() is False
    monkeypatch.delenv("PILOT_ENV")
    monkeypatch.setenv("PILOT_SECURE_COOKIES", "true")
    assert secure_cookies() is True


# --------------------------------------------------------- non-ASCII safety ---


def test_constant_time_equals_is_ascii_safe():
    assert constant_time_equals("abc", "abc")
    assert not constant_time_equals("abc", "abd")
    assert not constant_time_equals("abc", "abcd")
    assert not constant_time_equals("café", "cafe")
    assert not constant_time_equals("café", "café ")
    assert not constant_time_equals(None, "abc")
    assert not constant_time_equals("abc", None)
    assert constant_time_equals(b"bytes", "bytes")


def test_login_with_non_ascii_access_code_never_raises():
    auth = _auth()
    for code in ("pïlot-über", "\u00fcber", "日本語", "", "x" * 5000):
        session, reason = auth.login(ALICE, code)
        assert session is None
        assert reason == REASON_INVALID_CREDENTIALS


def test_csrf_validation_with_non_ascii_never_raises():
    auth = _auth()
    session = _login(auth)
    token = auth.csrf_token(session)
    assert token is not None
    assert auth.csrf_valid(session, token)
    for hostile in (token + "\u00e9", "\u00e9" + token, "日" * 10, "", None, 42, b"bytes"):
        assert auth.csrf_valid(session, hostile) is False
    assert auth.csrf_valid(None, token) is False
    assert auth.csrf_valid(session, token * 10) is False


def test_malformed_cookies_never_raise():
    auth = _auth()
    for raw in (
        "",
        "garbage",
        f"{SESSION_COOKIE}",
        f"{SESSION_COOKIE}=",
        f"{SESSION_COOKIE}=%%%%",
        f"{SESSION_COOKIE}=café; Path=/",
        f"{SESSION_COOKIE}=a.b.c",
        f"{SESSION_COOKIE}=" + "A" * 5000,
        "other=1; " + f"{SESSION_COOKIE}=x.y",
    ):
        assert auth.session_from_cookie(raw) is None
    assert auth.session_from_cookie(None) is None


# -------------------------------------------------------------- revocation ---


def test_logout_revokes_the_session_id():
    auth = _auth()
    session = _login(auth)
    cookie = f"{SESSION_COOKIE}={_cookie_value(auth, session)}"
    assert auth.session_from_cookie(cookie) is not None

    assert auth.logout(session) is True
    assert auth.revocations.is_revoked(session.session_id)
    assert auth.session_from_cookie(cookie) is None
    # Revocation is scoped to that session: a new login still works.
    fresh = _login(auth)
    assert fresh.session_id != session.session_id
    assert auth.session_from_cookie(f"{SESSION_COOKIE}={_cookie_value(auth, fresh)}")
    assert auth.logout(None) is False


def test_revocation_entries_expire():
    clock = {"now": 500.0}
    revocations = RevocationSet(ttl_seconds=60, clock=lambda: clock["now"])
    revocations.revoke("a" * 20)
    assert revocations.is_revoked("a" * 20)
    clock["now"] += 61
    assert not revocations.is_revoked("a" * 20)
    assert len(revocations) == 0
    revocations.revoke("")
    assert len(revocations) == 0


def test_revocation_set_is_bounded():
    assert RevocationSet().max_entries == MAX_REVOCATIONS
    revocations = RevocationSet(max_entries=3, clock=lambda: 0.0)
    for index in range(10):
        revocations.revoke(f"sid-{index:04d}")
    assert len(revocations) == 3
    assert revocations.is_revoked("sid-0009")
    assert not revocations.is_revoked("sid-0000")
    revocations.clear()
    assert len(revocations) == 0


def test_stateless_fallback_still_verifies_after_the_revocation_set_is_lost():
    """A restart clears the in-memory set; the cookie must not become a bypass."""
    auth = _auth()
    session = _login(auth)
    cookie = f"{SESSION_COOKIE}={_cookie_value(auth, session)}"
    token = auth.csrf_token(session)
    assert token is not None

    auth.revocations.clear()  # simulate a process restart
    recovered = auth.session_from_cookie(cookie)
    assert recovered is not None
    assert recovered.session_id == session.session_id
    # CSRF validation keeps working without any server-side session state.
    assert auth.csrf_valid(recovered, token)
    assert not auth.csrf_valid(recovered, "wrong-token")
    # ... but a revoked session stays revoked while the process remembers it.
    auth.logout(session)
    assert auth.session_from_cookie(cookie) is None


# ------------------------------------------------------------- rate limit ---


def test_rate_limiter_locks_out_after_the_configured_failures():
    clock = {"now": 100.0}
    limiter = LoginRateLimiter(
        max_failures=3, window_seconds=60, lockout_seconds=30, clock=lambda: clock["now"]
    )
    assert not limiter.is_locked("1.2.3.4")
    assert limiter.record_failure("1.2.3.4") == 1
    assert not limiter.is_locked("1.2.3.4")
    assert limiter.record_failure("1.2.3.4") == 2
    assert not limiter.is_locked("1.2.3.4")
    assert limiter.record_failure("1.2.3.4") == 3
    assert limiter.is_locked("1.2.3.4")
    assert limiter.retry_after("1.2.3.4") > 0
    # Other clients are unaffected.
    assert not limiter.is_locked("5.6.7.8")

    clock["now"] += 31
    assert not limiter.is_locked("1.2.3.4")
    assert limiter.retry_after("1.2.3.4") == 0


def test_rate_limiter_window_resets_and_success_clears():
    clock = {"now": 0.0}
    limiter = LoginRateLimiter(
        max_failures=2, window_seconds=10, lockout_seconds=5, clock=lambda: clock["now"]
    )
    limiter.record_failure("9.9.9.9")
    clock["now"] += 11
    assert limiter.record_failure("9.9.9.9") == 1  # window restarted
    limiter.record_success("9.9.9.9")
    assert not limiter.is_locked("9.9.9.9")
    assert limiter.record_failure("9.9.9.9") == 1
    assert len(limiter) == 1
    limiter.reset()
    assert len(limiter) == 0


def test_rate_limiter_is_bounded():
    limiter = LoginRateLimiter(max_failures=100, max_tracked=5, clock=lambda: 0.0)
    for index in range(50):
        limiter.record_failure(f"10.0.0.{index}")
    assert len(limiter) <= 5


def test_rate_limiter_from_env(monkeypatch):
    assert LoginRateLimiter.from_env().max_failures == 5
    monkeypatch.setenv("PILOT_LOGIN_MAX_FAILURES", "3")
    monkeypatch.setenv("PILOT_LOGIN_WINDOW_SECONDS", "60")
    monkeypatch.setenv("PILOT_LOGIN_LOCKOUT_SECONDS", "120")
    monkeypatch.setenv("PILOT_LOGIN_MAX_TRACKED_CLIENTS", "10")
    limiter = LoginRateLimiter.from_env()
    assert (limiter.max_failures, limiter.window_seconds) == (3, 60)
    assert (limiter.lockout_seconds, limiter.max_tracked) == (120, 10)
    # Out-of-range and junk values are clamped, never trusted.
    monkeypatch.setenv("PILOT_LOGIN_MAX_FAILURES", "99999")
    monkeypatch.setenv("PILOT_LOGIN_WINDOW_SECONDS", "not-a-number")
    assert LoginRateLimiter.from_env().max_failures == 100
    assert LoginRateLimiter.from_env().window_seconds == 300


def test_env_int_bounds(monkeypatch):
    assert env_int("MISSING_INT", 7, 1, 10) == 7
    monkeypatch.setenv("TEST_INT", "0")
    assert env_int("TEST_INT", 7, 1, 10) == 1
    monkeypatch.setenv("TEST_INT", "-5")
    assert env_int("TEST_INT", 7, 1, 10) == 1
    monkeypatch.setenv("TEST_INT", "999")
    assert env_int("TEST_INT", 7, 1, 10) == 10
    monkeypatch.setenv("TEST_INT", "abc")
    assert env_int("TEST_INT", 7, 1, 10) == 7


def test_environment_values_are_used_when_arguments_are_omitted(monkeypatch):
    monkeypatch.setenv("PILOT_ACCESS_CODE", STRONG_CODE)
    monkeypatch.setenv("SESSION_SECRET", STRONG_SECRET)
    monkeypatch.setenv("PILOT_EMAILS", f" {ALICE} , {BOB.upper()} ")
    auth = PilotAuth()
    assert auth.configured()
    assert auth.allowed_emails == frozenset({ALICE, BOB})
    session, failure = auth.login(BOB.upper(), STRONG_CODE)
    assert failure is None and session is not None
    assert session.email == BOB


def test_explicit_empty_argument_does_not_fall_back_to_the_environment(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", STRONG_SECRET)
    monkeypatch.setenv("PILOT_EMAILS", ALICE)
    auth = PilotAuth(session_secret="")
    assert auth.session_secret == ""
    assert not auth.configured()


def test_allowed_emails_are_casefolded_and_trimmed():
    auth = _auth(allowed_emails=" Alice@Example.COM ,, bob@example.com ")
    assert auth.allowed_emails == frozenset({ALICE, BOB})
    session, failure = auth.login("ALICE@EXAMPLE.com", STRONG_CODE)
    assert failure is None and session is not None
    assert session.email == ALICE


def test_cookie_header_flags():
    header = _auth().cookie_header(_login(_auth()))
    assert header is not None
    assert "HttpOnly" in header
    assert "SameSite=Strict" in header
    assert "Path=/" in header
    assert f"Max-Age={SESSION_TTL_SECONDS}" in header


def test_rotating_the_session_secret_invalidates_previously_issued_cookies(
    monkeypatch,
):
    monkeypatch.setenv("PILOT_ACCESS_CODE", STRONG_CODE)
    monkeypatch.setenv("PILOT_EMAILS", ALICE)
    monkeypatch.setenv("SESSION_SECRET", "seed-value-that-is-long-enough-1234")
    first = PilotAuth()
    session = _login(first)
    cookie = f"{SESSION_COOKIE}={_cookie_value(first, session)}"
    assert first.configured()
    assert first.session_from_cookie(cookie) is not None

    # Rotating SESSION_SECRET is the global kill switch for live cookies.
    monkeypatch.setenv("SESSION_SECRET", "rotated-value-that-is-long-enough-5678")
    second = PilotAuth()
    assert second.configured()
    assert second.session_from_cookie(cookie) is None


def test_no_secret_material_is_exposed_in_reprs():
    auth = _auth()
    session = _login(auth)
    assert STRONG_SECRET not in repr(auth)
    assert STRONG_CODE not in repr(session)
    header = auth.cookie_header(session)
    assert header is not None
    assert STRONG_SECRET not in header


def test_os_environ_is_not_mutated_by_construction():
    before = dict(os.environ)
    _auth()
    assert dict(os.environ) == before
