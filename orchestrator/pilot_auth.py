"""Invite-only pilot authentication for the Objection Copilot web app.

Security contract
-----------------
* **Fail closed.** Every verification path returns ``None``/``False`` while the
  pilot is misconfigured. A missing, short or placeholder ``SESSION_SECRET`` can
  therefore never sign or verify a token (no empty-key HMAC forgery), and in
  production/pilot mode an empty ``PILOT_EMAILS`` allowlist means "not
  configured" rather than "everyone is invited".
* **No CSRF token in the cookie.** The cookie payload carries the version,
  email, session id, issued-at and expiry only. The expected CSRF token is
  derived with HMAC from the server secret and the session id, and the client
  keeps it in memory from the login response, so holding the cookie does not
  reveal a usable CSRF token.
* **Server-side logout.** :meth:`PilotAuth.logout` records the session id in a
  bounded, expiring in-memory revocation set, so a replayed cookie is rejected.
  The set is per process: restarting the service clears it and rotating
  ``SESSION_SECRET`` stays the global kill switch. Revocation is only ever
  *extra* state, so the stateless path (verify signature + expiry) keeps
  working safely when the set is empty.
* **ASCII-safe constant-time comparison.** Secret comparisons hash both sides
  and compare bytes, so non-ASCII input can never raise ``TypeError`` and turn
  an auth check into a 500.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from collections import OrderedDict
from dataclasses import dataclass
from http.cookies import CookieError, SimpleCookie
from typing import Callable, Optional

SESSION_COOKIE = "agentic_gtm_session"
SESSION_TTL_SECONDS = 8 * 60 * 60
SESSION_PAYLOAD_VERSION = 1

MIN_ACCESS_CODE_LENGTH = 12
MIN_ACCESS_CODE_DISTINCT_CHARS = 6
MIN_SESSION_SECRET_LENGTH = 32
MIN_SESSION_SECRET_DISTINCT_CHARS = 12
MAX_REVOCATIONS = 10_000
MAX_TRACKED_CLIENTS = 10_000
MAX_HEADER_TOKEN_LENGTH = 128

_TRUTHY = frozenset({"1", "true", "yes", "on"})
_FALSY = frozenset({"0", "false", "no", "off"})
_PILOT_ENVIRONMENTS = frozenset(
    {"prod", "production", "pilot", "render", "stage", "staging"}
)
_ENVIRONMENT_VARS = ("PILOT_ENV", "APP_ENV", "ENVIRONMENT", "ENV")

# Placeholder secrets that pass a naive length check but carry no entropy.
_PLACEHOLDER_MARKERS = (
    "changeme",
    "change-me",
    "replace-me",
    "replaceme",
    "placeholder",
    "your-secret",
    "your_secret",
    "yoursecret",
    "example",
    "todo",
    "session-secret",
    "test-secret",
    "dev-secret",
    "local-secret",
    "notasecret",
    "aaaaaaaa",
    "0123456789",
    "1234567890",
)
# Dictionary-shaped codes that clear a length and diversity bar. A shared invite
# code is the one secret a pilot is likely to keep in a chat window, so the
# obvious weak choices are rejected outright.
_WEAK_ACCESS_CODE_MARKERS = (
    "password",
    "passwort",
    "letmein",
    "welcome",
    "qwerty",
    "iloveyou",
    "admin",
    "pilot123",
    "access",
)
_SESSION_ID_RE = re.compile(r"\A[A-Za-z0-9_-]{16,64}\Z")

# Coarse failure reasons. The HTTP layer maps every one of them to the same
# generic response so allowlist membership is never revealed; the reason is
# only used for safe structured logging.
REASON_UNCONFIGURED = "auth_unconfigured"
REASON_INVALID_EMAIL = "invalid_email"
REASON_INVALID_CREDENTIALS = "invalid_credentials"
REASON_NOT_ON_ALLOWLIST = "not_on_allowlist"


def env_flag(name: str, default: bool = False) -> bool:
    """Read a boolean environment flag, falling back to ``default``."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    value = raw.strip().casefold()
    if value in _TRUTHY:
        return True
    if value in _FALSY:
        return False
    return default


def env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    """Read a bounded integer environment value."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        return default
    return max(min(value, maximum), minimum)


def pilot_mode() -> bool:
    """True when a non-empty invite allowlist is mandatory for this deployment."""
    if os.environ.get("PILOT_ALLOWLIST_REQUIRED", "").strip():
        return env_flag("PILOT_ALLOWLIST_REQUIRED", True)
    if env_flag("RENDER"):
        return True
    return any(
        os.environ.get(name, "").strip().casefold() in _PILOT_ENVIRONMENTS
        for name in _ENVIRONMENT_VARS
    )


def constant_time_equals(left: object, right: object) -> bool:
    """Length-independent, non-ASCII-safe constant-time comparison.

    Both sides are encoded to bytes and hashed before comparison, so a
    non-ASCII value compares False instead of raising ``TypeError``, and the
    comparison does not leak the length of either secret.
    """
    if left is None or right is None:
        return False
    left_bytes = left if isinstance(left, bytes) else str(left).encode("utf-8", "replace")
    right_bytes = (
        right if isinstance(right, bytes) else str(right).encode("utf-8", "replace")
    )
    return hmac.compare_digest(
        hashlib.sha256(left_bytes).digest(), hashlib.sha256(right_bytes).digest()
    )


def secure_cookies() -> bool:
    """Whether to mark cookies ``Secure`` and emit HSTS.

    Defaults on for any pilot-like environment, not only Render, so a Docker or
    Fly deployment does not silently serve its session cookie over plaintext
    because it forgot to set one platform-specific variable. `PILOT_SECURE_COOKIES`
    overrides the inference in both directions, which is what a local http-only
    development loop needs.
    """
    return env_flag("PILOT_SECURE_COOKIES", default=env_flag("RENDER") or pilot_mode())


def session_secret_is_strong(secret: Optional[str]) -> bool:
    """Minimum entropy gate for ``SESSION_SECRET``."""
    if not isinstance(secret, str):
        return False
    if len(secret) < MIN_SESSION_SECRET_LENGTH:
        return False
    if len(set(secret)) < MIN_SESSION_SECRET_DISTINCT_CHARS:
        return False
    lowered = secret.casefold()
    return not any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def access_code_is_strong(code: Optional[str]) -> bool:
    """Entropy gate for the shared invite access code.

    The access code is the weakest link in the chain: every pilot user shares
    one, and login throttling is per client address, so a code that is merely
    long enough can be ground down from many source addresses. It therefore
    gets the same three checks as the session secret — length, character
    diversity, and a placeholder denylist — so `password` or `12345678` cannot
    be mistaken for a real one.
    """
    if not isinstance(code, str) or len(code) < MIN_ACCESS_CODE_LENGTH:
        return False
    if len(set(code)) < MIN_ACCESS_CODE_DISTINCT_CHARS:
        return False
    lowered = code.casefold()
    if any(marker in lowered for marker in _PLACEHOLDER_MARKERS):
        return False
    return not any(marker in lowered for marker in _WEAK_ACCESS_CODE_MARKERS)


@dataclass(frozen=True)
class Session:
    """A verified session. The CSRF token is derived, never stored here."""

    email: str
    session_id: str
    issued_at: int
    expires_at: int


class RevocationSet:
    """Bounded, expiring set of revoked session ids held in process memory."""

    def __init__(
        self,
        *,
        ttl_seconds: int = SESSION_TTL_SECONDS,
        max_entries: int = MAX_REVOCATIONS,
        clock: Callable[[], float] = time.time,
    ):
        self._entries: "OrderedDict[str, float]" = OrderedDict()
        self.ttl_seconds = max(int(ttl_seconds), 1)
        self.max_entries = max(int(max_entries), 1)
        self._clock = clock

    def revoke(self, session_id: str, *, ttl_seconds: Optional[int] = None) -> None:
        if not session_id:
            return
        now = self._clock()
        ttl = self.ttl_seconds if ttl_seconds is None else max(int(ttl_seconds), 1)
        self._entries[session_id] = now + ttl
        self._entries.move_to_end(session_id)
        self._purge(now)

    def is_revoked(self, session_id: str) -> bool:
        if not session_id:
            return False
        now = self._clock()
        self._purge(now)
        return session_id in self._entries

    def _purge(self, now: float) -> None:
        while self._entries:
            oldest_id, oldest_expiry = next(iter(self._entries.items()))
            if oldest_expiry > now:
                break
            self._entries.pop(oldest_id, None)
        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)

    def clear(self) -> None:
        self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)


@dataclass
class _AttemptState:
    failures: int = 0
    first_failure: float = 0.0
    locked_until: float = 0.0


class LoginRateLimiter:
    """Per-client failure counter with a fixed lockout window.

    Counts only failed authentication attempts, so a shared office IP behind one
    NAT is not penalised by successful use.
    """

    def __init__(
        self,
        *,
        max_failures: int = 5,
        window_seconds: int = 300,
        lockout_seconds: int = 900,
        max_tracked: int = MAX_TRACKED_CLIENTS,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.max_failures = max(int(max_failures), 1)
        self.window_seconds = max(int(window_seconds), 1)
        self.lockout_seconds = max(int(lockout_seconds), 0)
        self.max_tracked = max(int(max_tracked), 1)
        self._clock = clock
        self._clients: dict[str, _AttemptState] = {}

    @classmethod
    def from_env(cls) -> "LoginRateLimiter":
        return cls(
            max_failures=env_int("PILOT_LOGIN_MAX_FAILURES", 5, 1, 100),
            window_seconds=env_int("PILOT_LOGIN_WINDOW_SECONDS", 300, 1, 86_400),
            lockout_seconds=env_int("PILOT_LOGIN_LOCKOUT_SECONDS", 900, 0, 86_400),
            max_tracked=env_int("PILOT_LOGIN_MAX_TRACKED_CLIENTS", MAX_TRACKED_CLIENTS, 1, 1_000_000),
        )

    def _state(self, client: str) -> _AttemptState:
        state = self._clients.get(client)
        if state is None:
            state = _AttemptState()
            self._clients[client] = state
        return state

    def is_locked(self, client: str) -> bool:
        state = self._clients.get(client)
        if state is None:
            return False
        return state.locked_until > self._clock()

    def retry_after(self, client: str) -> int:
        """Seconds until the lockout expires (0 when not locked)."""
        state = self._clients.get(client)
        if state is None:
            return 0
        remaining = state.locked_until - self._clock()
        return max(int(remaining) + 1, 0) if remaining > 0 else 0

    def record_failure(self, client: str) -> int:
        now = self._clock()
        state = self._state(client)
        if state.failures == 0 or now - state.first_failure > self.window_seconds:
            state.failures = 1
            state.first_failure = now
        else:
            state.failures += 1
        if state.failures >= self.max_failures and self.lockout_seconds > 0:
            state.locked_until = now + self.lockout_seconds
        self._evict(now)
        return state.failures

    def record_success(self, client: str) -> None:
        self._clients.pop(client, None)

    def _evict(self, now: float) -> None:
        if len(self._clients) <= self.max_tracked:
            return
        for client in [
            key
            for key, state in self._clients.items()
            if state.locked_until <= now and state.first_failure + self.window_seconds <= now
        ]:
            self._clients.pop(client, None)
            if len(self._clients) <= self.max_tracked:
                return
        while len(self._clients) > self.max_tracked:
            self._clients.pop(next(iter(self._clients)))

    def reset(self) -> None:
        self._clients.clear()

    def __len__(self) -> int:
        return len(self._clients)


class PilotAuth:
    """Invite-code + allowlist gate that issues signed, revocable sessions."""

    def __init__(
        self,
        access_code: str | None = None,
        session_secret: str | None = None,
        allowed_emails: str | None = None,
        *,
        require_allowlist: bool | None = None,
        revocations: RevocationSet | None = None,
        clock: Callable[[], float] = time.time,
    ):
        # An explicitly passed value always wins (including ""), so tests and
        # callers can force an unconfigured pilot without touching the process
        # environment.
        self.access_code = (
            access_code if access_code is not None else os.environ.get("PILOT_ACCESS_CODE", "")
        )
        self.session_secret = (
            session_secret
            if session_secret is not None
            else os.environ.get("SESSION_SECRET", "")
        )
        raw_emails = (
            allowed_emails
            if allowed_emails is not None
            else os.environ.get("PILOT_EMAILS", "")
        )
        self.allowed_emails = frozenset(
            email.strip().casefold()
            for email in raw_emails.split(",")
            if email.strip()
        )
        self.require_allowlist = (
            pilot_mode() if require_allowlist is None else bool(require_allowlist)
        )
        self._clock = clock
        self.revocations = revocations if revocations is not None else RevocationSet(clock=clock)

    # ------------------------------------------------------------------
    # configuration
    # ------------------------------------------------------------------
    def problems(self) -> tuple[str, ...]:
        """Configuration problems that make the pilot unconfigured (safe to log)."""
        issues: list[str] = []
        if not access_code_is_strong(self.access_code):
            issues.append("access_code_missing_or_weak")
        if not session_secret_is_strong(self.session_secret):
            issues.append("session_secret_missing_or_weak")
        if not self.allowed_emails and self.require_allowlist:
            issues.append("allowlist_missing")
        return tuple(issues)

    def configured(self) -> bool:
        return not self.problems()

    def _secret_key(self) -> bytes | None:
        if not session_secret_is_strong(self.session_secret):
            return None
        return self.session_secret.encode("utf-8")

    # ------------------------------------------------------------------
    # signing
    # ------------------------------------------------------------------
    def _sign(self, payload: bytes) -> str | None:
        key = self._secret_key()
        if key is None:
            return None
        digest = hmac.new(key, payload, hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")

    def _derive_csrf(self, session_id: str) -> str | None:
        key = self._secret_key()
        if key is None or not _SESSION_ID_RE.match(session_id):
            return None
        digest = hmac.new(key, b"csrf\x00" + session_id.encode("ascii"), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")[:43]

    def _encode(self, session: Session) -> str | None:
        payload = json.dumps(
            {
                "v": SESSION_PAYLOAD_VERSION,
                "email": session.email,
                "sid": session.session_id,
                "iat": session.issued_at,
                "exp": session.expires_at,
            },
            separators=(",", ":"),
        ).encode("utf-8")
        signature = self._sign(payload)
        if signature is None:
            return None
        encoded = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
        return f"{encoded}.{signature}"

    def _decode(self, token: str) -> Session | None:
        if self._secret_key() is None:
            return None
        try:
            encoded, signature = token.split(".", 1)
            payload = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
            expected = self._sign(payload)
            if expected is None or not constant_time_equals(signature, expected):
                return None
            data = json.loads(payload.decode("utf-8"))
            if not isinstance(data, dict) or data.get("v") != SESSION_PAYLOAD_VERSION:
                return None
            session_id = data["sid"]
            email = data["email"]
            if not isinstance(session_id, str) or not _SESSION_ID_RE.match(session_id):
                return None
            if not isinstance(email, str) or not email:
                return None
            expires_at = int(data["exp"])
            issued_at = int(data["iat"])
        except (AttributeError, binascii.Error, KeyError, TypeError, ValueError):
            return None
        if expires_at <= int(self._clock()):
            return None
        if self.revocations.is_revoked(session_id):
            return None
        return Session(
            email=email.casefold(),
            session_id=session_id,
            issued_at=issued_at,
            expires_at=expires_at,
        )

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def login(self, email: str, access_code: str) -> tuple[Session | None, str | None]:
        """Validate credentials. Returns ``(session, None)`` or ``(None, reason)``."""
        normalized_email = email.strip().casefold() if isinstance(email, str) else ""
        if not self.configured():
            return None, REASON_UNCONFIGURED
        if not normalized_email or "@" not in normalized_email or len(normalized_email) > 254:
            return None, REASON_INVALID_EMAIL
        # Compare the access code before the allowlist so a wrong code and a
        # non-invited address cost the same; the caller renders one generic
        # message for every failure reason.
        if not constant_time_equals(access_code, self.access_code):
            return None, REASON_INVALID_CREDENTIALS
        if self.allowed_emails and normalized_email not in self.allowed_emails:
            return None, REASON_NOT_ON_ALLOWLIST
        now = int(self._clock())
        session = Session(
            email=normalized_email,
            session_id=secrets.token_urlsafe(18),
            issued_at=now,
            expires_at=now + SESSION_TTL_SECONDS,
        )
        return session, None

    def logout(self, session: Session | None) -> bool:
        """Revoke a session server-side. Returns True when a session was revoked."""
        if session is None:
            return False
        ttl = max(int(session.expires_at - self._clock()), 1)
        self.revocations.revoke(session.session_id, ttl_seconds=ttl)
        return True

    def session_from_cookie(self, cookie_header: str | None) -> Session | None:
        """Verify a session cookie. Returns ``None`` when auth is unconfigured."""
        if not self.configured() or not cookie_header:
            return None
        cookies: SimpleCookie = SimpleCookie()
        try:
            cookies.load(cookie_header)
        except (CookieError, ValueError):
            return None
        morsel = cookies.get(SESSION_COOKIE)
        if morsel is None or not morsel.value:
            return None
        return self._decode(morsel.value)

    def csrf_token(self, session: Session | None) -> str | None:
        """Derived CSRF token for a session; the client holds it in memory."""
        if session is None:
            return None
        return self._derive_csrf(session.session_id)

    def csrf_valid(self, session: Session | None, provided: object) -> bool:
        if session is None or not isinstance(provided, str):
            return False
        candidate = provided.strip()
        if not candidate or len(candidate) > MAX_HEADER_TOKEN_LENGTH:
            return False
        try:
            candidate.encode("ascii")
        except UnicodeEncodeError:
            return False
        expected = self._derive_csrf(session.session_id)
        if expected is None:
            return False
        return constant_time_equals(candidate, expected)

    def cookie_header(self, session: Session) -> str | None:
        """Signed session cookie, or ``None`` when the pilot cannot sign."""
        encoded = self._encode(session)
        if encoded is None:
            return None
        return (
            f"{SESSION_COOKIE}={encoded}; Path=/; HttpOnly; "
            f"SameSite=Strict; Max-Age={SESSION_TTL_SECONDS}"
            + ("; Secure" if secure_cookies() else "")
        )

    def clear_cookie_header(self) -> str:
        return (
            f"{SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"
            + ("; Secure" if secure_cookies() else "")
        )
