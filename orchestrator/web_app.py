"""Render entrypoint for the keyboard-first Objection Copilot.

Runtime contract
----------------
* **Liveness vs readiness.** ``/healthz`` is liveness only (always 200, no
  dependency checks). ``/readyz`` is readiness: it fails when authentication is
  unconfigured, the copilot feature flag is off, the counsel gate fails, or the
  store cannot be reached. ``/v1/health`` keeps its legacy shape and status.
* **The counsel gate sits on the serving path.** When the feature flag is on,
  every ``approved`` status in the card set must be named by a ``Decided`` row
  in ``legal/COUNSEL-DECISION-LOG.md``. An unbacked approval — or a log the
  server cannot read — disables the copilot the same way the feature flag
  does: fail closed, readiness reports it, drafts are refused. See
  :func:`counsel.assert_counsel_status_gate`.
* **One request id.** Computed once per request, stored on the request, and
  reused in both the JSON body and the ``X-Request-ID`` response header.
* **Safe logging.** Every security-relevant event goes through
  :func:`log_safe_event`, which only accepts allowlisted, sanitized fields. No
  body, header, cookie, query string or secret is ever logged.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import html
import inspect
import json
import logging
import os
import secrets
import sys
import uuid
from contextlib import suppress
from pathlib import Path
from typing import Any, Optional

from aiohttp import web
from pydantic import ValidationError

from orchestrator.objection_copilot import (
    FeedbackRequest,
    ObjectionCopilot,
    ObjectionRequest,
    UnsupportedObjectionError,
)
from orchestrator.objection_copilot.counsel import assert_counsel_status_gate
from orchestrator.pilot_auth import (
    LoginRateLimiter,
    PilotAuth,
    Session,
    access_code_is_strong,
    env_flag,
    secure_cookies,
    session_secret_is_strong,
)
from orchestrator.pilot_store import PilotStore, PilotStoreConflictError
from orchestrator.security import limits
from orchestrator.security.client_id import client_id
from orchestrator.security.logging import configure_stdout, log_safe_event, principal_tag
from orchestrator.security.pilot_metrics import record_outcome

logger = logging.getLogger(__name__)
WEB_ROOT = Path(__file__).resolve().parents[1] / "web"

SERVICE_NAME = "objection-copilot"
MAX_BODY_BYTES = 16_384
MAX_REQUEST_ID_LENGTH = 100
MIN_REQUEST_ID_LENGTH = 8
HSTS_MAX_AGE = 31_536_000
GENERIC_LOGIN_FAILURE = "Invalid email or access code"
GENERIC_UNAUTHORIZED = "Sign in to use the pilot"
_REQUEST_ID_KEY: web.RequestKey[str] = web.RequestKey("request_id")

# Application keys, exposed so tests and operators can inspect the wiring.
AUTH_KEY: web.AppKey[PilotAuth] = web.AppKey("pilot_auth", PilotAuth)
STORE_KEY: web.AppKey[PilotStore] = web.AppKey("pilot_store", PilotStore)
RATE_LIMITER_KEY: web.AppKey[LoginRateLimiter] = web.AppKey(
    "pilot_login_rate_limiter", LoginRateLimiter
)
DEMO_MODE_KEY: web.AppKey[bool] = web.AppKey("demo_mode", bool)
DEMO_COOKIE_KEY: web.AppKey[str] = web.AppKey("demo_session_cookie", str)

DEMO_BANNER = (
    "Demo mode — synthetic input only — cards pending counsel review — not legal advice"
)
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "[::1]"})


def _is_loopback(host: str) -> bool:
    """True for a bind address that cannot accept off-machine traffic."""
    return host.strip().casefold() in _LOOPBACK_HOSTS


def _mint_demo_auth() -> tuple[PilotAuth, str]:
    """In-process credentials for this demo process. Not written to disk or logs."""
    for _ in range(8):
        access_code = secrets.token_urlsafe(18)
        session_secret = secrets.token_urlsafe(32)
        if not access_code_is_strong(access_code) or not session_secret_is_strong(session_secret):
            continue
        auth = PilotAuth(
            access_code=access_code,
            session_secret=session_secret,
            allowed_emails="demo@localhost",
            require_allowlist=True,
        )
        session, _reason = auth.login("demo@localhost", auth.access_code)
        if session is None:
            continue
        cookie = auth.cookie_header(session)
        if cookie:
            return auth, cookie
    raise RuntimeError("demo mode could not mint an in-process session")


def _request_id(request: web.Request) -> str:
    """Compute the request id once per request and reuse it everywhere."""
    cached = request.get(_REQUEST_ID_KEY)
    if cached:
        return str(cached)
    value = _sanitize_request_id(request.headers.get("X-Request-ID", ""))
    value = value or uuid.uuid4().hex
    request[_REQUEST_ID_KEY] = value
    return value


def _sanitize_request_id(raw: str) -> str:
    """Accept a client-supplied id only in a narrow, collision-resistant shape.

    A permissive id (any printable ASCII, down to one character) lets one
    caller mint the same id as another and make two requests indistinguishable
    in the log. Restricting the alphabet and length keeps ids correlatable
    without letting a client squat on someone else's identifier.
    """
    candidate = raw.strip()
    if not MIN_REQUEST_ID_LENGTH <= len(candidate) <= MAX_REQUEST_ID_LENGTH:
        return ""
    if not all(char.isalnum() or char in "._-" for char in candidate):
        return ""
    return candidate


def _error(
    request: web.Request,
    status: int,
    code: str,
    message: str,
    *,
    event: str = "request_rejected",
    reason: Optional[str] = None,
    principal: Optional[str] = None,
    client: Optional[str] = None,
    error_type: Optional[str] = None,
) -> web.Response:
    request_id = _request_id(request)
    log_safe_event(
        logger,
        logging.INFO if status < 500 else logging.WARNING,
        event,
        status_code=status,
        reason=reason or code,
        request_id=request_id,
        principal=principal,
        client=client or request.remote,
        error_type=error_type,
    )
    response = web.json_response(
        {"code": code, "message": message, "request_id": request_id},
        status=status,
    )
    response.headers["X-Request-ID"] = request_id
    return response


def _pilot_outcome(result: Any) -> str:
    """Map one response to its closed outcome vocabulary.

    A clarify is not a failed draft: the system did the right thing by refusing
    to guess, and the pilot question is how often that happens. It gets its own
    outcome so "the router could not answer" is never folded into "the answer
    was rejected", which would make the refusal rate look like a defect rate.
    """
    if result.clarification is not None:
        reason = result.clarification.reason
        return "clarify_ambiguous" if reason == "ambiguous_match" else "clarify_weak"
    if result.status == "ready_for_ae_review":
        return "draft_ready"
    return "draft_blocked"


def _log_pilot_outcome(
    request: web.Request,
    email: str,
    *,
    outcome: str,
    objection_id: str = "none",
    match_method: str = "none",
) -> None:
    """Count one outcome so Gate 6 evidence is derivable from logs.

    Delegates to `orchestrator.security.pilot_metrics`, which owns the closed
    vocabulary. The security logger is not used for this: its allowlist is
    narrow on purpose, and widening it to carry product dimensions would trade an
    audit property for a reporting convenience.
    """
    record_outcome(
        outcome,
        objection_id=objection_id,
        match_method=match_method,
        principal_tag=principal_tag(email),
        request_id=_request_id(request),
    )


async def _release_idempotency(store: Any, email: str, key: str) -> None:
    """Drop an unbound claim so a corrected retry is not locked out.

    Only a claim with no `run_id` is removed, so a concurrent request that
    already completed is never erased. Failures are logged and swallowed: the
    claim expires on its own, and losing it must not fail the user's request.
    """
    releaser = getattr(store, "release_idempotency", None)
    if releaser is None:
        return
    try:
        await releaser(email, key)
    except Exception as exc:  # pragma: no cover - defensive
        log_safe_event(
            logger,
            logging.WARNING,
            "idempotency_release_failed",
            status_code=202,
            reason="release_failed",
            error_type=type(exc).__name__,
        )


def _validation_summary(exc: ValidationError) -> str:
    """Compact, non-reflecting description of a validation failure.

    Field locations and error types are enough for a client to fix the request
    and contain no caller-supplied text, so a hostile payload cannot be used to
    reflect content back through the API.
    """
    parts = []
    for error in exc.errors():
        location = ".".join(str(item) for item in error.get("loc", ())) or "body"
        parts.append(f"{location}: {error.get('type', 'invalid')}")
    return "; ".join(parts[:10]) or "Request body failed validation"


def _client_id(request: web.Request) -> str:
    """Client identity for rate limiting.

    Delegates to the shared policy so the pilot app and the legacy API cannot
    drift apart: the socket peer wins unless the peer is a configured trusted
    proxy, in which case the forwarded client address is used.
    """
    return client_id(request)


def _session(request: web.Request, auth: PilotAuth) -> Session | None:
    return auth.session_from_cookie(request.headers.get("Cookie"))


def _protected(
    request: web.Request, auth: PilotAuth
) -> tuple[Session | None, web.Response | None]:
    session = _session(request, auth)
    if session is None:
        return None, _error(
            request,
            401,
            "UNAUTHORIZED",
            GENERIC_UNAUTHORIZED,
            event="auth_rejected",
            reason="no_valid_session",
            client=_client_id(request),
        )
    return session, None


def _protected_write(
    request: web.Request, auth: PilotAuth
) -> tuple[Session | None, web.Response | None]:
    session, failure = _protected(request, auth)
    if failure is not None:
        return None, failure
    if not auth.csrf_valid(session, request.headers.get("X-CSRF-Token")):
        return None, _error(
            request,
            403,
            "CSRF_INVALID",
            "A valid CSRF token is required",
            event="csrf_rejected",
            reason="invalid_csrf_token",
            principal=principal_tag(session.email if session else None),
            client=_client_id(request),
        )
    return session, None


async def _body(request: web.Request) -> dict[str, Any]:
    try:
        raw = await request.text()
        if len(raw.encode("utf-8")) > MAX_BODY_BYTES:
            raise ValueError("body too large")
        value = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
        raise ValueError("Request body must be valid JSON and no larger than 16KB") from exc
    if not isinstance(value, dict):
        raise ValueError("Request body must be a JSON object")
    return value


def _enabled() -> bool:
    return env_flag("OBJECTION_COPILOT_ENABLED", False)


def _counsel_gate_block() -> str | None:
    """Serve-path check on counsel approval, evaluated once at startup.

    Returns ``None`` when nothing is approved or every approval is named by a
    ``Decided`` row; a short reason code when the copilot must not serve. Failure
    is fail-closed rather than advisory, so the reasons are closed vocabulary:
    a log the process cannot read and an approval no recorded decision names.
    Reason codes never carry card text or log content.
    """
    try:
        assert_counsel_status_gate()
    except (FileNotFoundError, NotADirectoryError, PermissionError):
        return "counsel_log_unreadable"
    except ValueError:
        return "unbacked_counsel_approval"
    return None


async def _store_ready(store: PilotStore) -> bool:
    """Readiness of the persistence layer (never raises)."""
    ping = getattr(store, "ping", None)
    if callable(ping):
        try:
            result = ping()
            if inspect.isawaitable(result):
                result = await result
        except Exception:  # readiness must never raise
            return False
        return result is not False
    pool = getattr(store, "pool", None)
    if pool is not None:
        try:
            await pool.fetchval("SELECT 1")
        except Exception:  # readiness must never raise
            return False
    return True


def _security_headers(response: web.StreamResponse) -> web.StreamResponse:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'self'"
    )
    response.headers["Cache-Control"] = "no-store"
    if secure_cookies():
        # Behind TLS. Inferred from the environment, not just RENDER, so a
        # non-Render pilot deployment still gets HSTS.
        response.headers["Strict-Transport-Security"] = (
            f"max-age={HSTS_MAX_AGE}; includeSubDomains"
        )
    return response


def create_app(
    copilot: ObjectionCopilot | None = None,
    auth: PilotAuth | None = None,
    store: PilotStore | None = None,
    *,
    rate_limiter: LoginRateLimiter | None = None,
    enabled: bool | None = None,
    demo: bool = False,
) -> web.Application:
    copilot = copilot or ObjectionCopilot()
    demo_mode = bool(demo)
    demo_cookie: str | None = None
    # Demo is this process only: in-memory store, no persisted feature flag.
    if demo_mode and store is None:
        store = PilotStore(force_memory=True)
    else:
        store = store or PilotStore()
    if demo_mode and auth is None:
        auth, demo_cookie = _mint_demo_auth()
    else:
        auth = auth or PilotAuth()
    limiter = rate_limiter if rate_limiter is not None else LoginRateLimiter.from_env()
    # Bounds that per-client throttling cannot provide on its own: total login
    # failures across all clients, and writes per authenticated session.
    login_ceiling = limits.from_env("PILOT_LOGIN_CEILING", 50, 600)
    write_budget = limits.from_env("PILOT_WRITE_BUDGET", 120, 3600)
    # Demo forces the copilot on for this process even if the caller passed
    # enabled=False. It does not write OBJECTION_COPILOT_ENABLED.
    if demo_mode:
        copilot_enabled = True
    else:
        copilot_enabled = _enabled() if enabled is None else bool(enabled)
    # Evaluated once per process. A gate that re-reads the decision log on
    # every request would turn a filesystem hiccup into a 503 storm; the log
    # has to be edited and the process restarted (or redeployed) for the
    # approval state to change anyway.
    counsel_block: str | None = _counsel_gate_block() if copilot_enabled else None
    if counsel_block:
        log_safe_event(
            logger,
            logging.WARNING,
            "counsel_gate_blocked",
            status_code=503,
            reason=counsel_block,
        )

    @web.middleware
    async def security_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
        try:
            response = await handler(request)
        except web.HTTPException:
            raise
        except Exception as exc:  # never leak internals to the client
            return _error(
                request,
                500,
                "INTERNAL_ERROR",
                "The request could not be completed",
                event="request_error",
                reason="unhandled_exception",
                client=_client_id(request),
                error_type=type(exc).__name__,
            )
        _security_headers(response)
        response.headers["X-Request-ID"] = _request_id(request)
        return response

    async def healthz(request: web.Request) -> web.Response:
        """Liveness: the process is up and serving. No dependency checks."""
        return web.json_response({"status": "ok", "service": SERVICE_NAME})

    async def legacy_health(request: web.Request) -> web.Response:
        """Kept for existing uptime checks: reports the feature flag."""
        if counsel_block or not copilot_enabled:
            return web.json_response(
                {"status": "disabled", "service": SERVICE_NAME},
                status=503,
            )
        return web.json_response({"status": "ok", "service": SERVICE_NAME})

    async def readyz(request: web.Request) -> web.Response:
        """Readiness: the service can actually serve pilot traffic."""
        auth_ready = auth.configured()
        copilot_ready = copilot_enabled
        store_ready = await _store_ready(store)
        checks = {
            "auth_configured": auth_ready,
            "copilot_enabled": copilot_ready,
            "store_reachable": store_ready,
            "counsel_status_backed": not bool(counsel_block),
        }
        ready = all(checks.values())
        if not ready:
            log_safe_event(
                logger,
                logging.WARNING,
                "readiness_failed",
                status_code=503,
                reason=",".join(name for name, ok in checks.items() if not ok)[:64],
                request_id=_request_id(request),
            )
        return web.json_response(
            {
                "status": "ready" if ready else "not_ready",
                "service": SERVICE_NAME,
                "checks": checks,
            },
            status=200 if ready else 503,
        )

    async def login(request: web.Request) -> web.Response:
        client = _client_id(request)
        if limiter.is_locked(client):
            retry_after = limiter.retry_after(client)
            response = _error(
                request,
                429,
                "RATE_LIMITED",
                "Too many sign-in attempts. Try again later.",
                event="login_locked",
                reason="rate_limited",
                client=client,
            )
            response.headers["Retry-After"] = str(max(retry_after, 1))
            return response
        # Process-wide ceiling. Per-client throttling alone is defeated by
        # rotating source addresses against one shared access code, so the
        # total volume of failures is bounded too.
        allowed, global_retry = login_ceiling.check("global")
        if not allowed:
            response = _error(
                request,
                429,
                "RATE_LIMITED",
                "Too many sign-in attempts. Try again later.",
                event="login_locked",
                reason="global_rate_limited",
                client=client,
            )
            response.headers["Retry-After"] = str(global_retry)
            return response
        try:
            data = await _body(request)
        except ValueError as exc:
            return _error(
                request,
                400,
                "INVALID_JSON",
                str(exc),
                event="login_rejected",
                reason="invalid_body",
                client=client,
            )
        raw_email = data.get("email")
        raw_code = data.get("access_code")
        session, failure = auth.login(
            raw_email if isinstance(raw_email, str) else "",
            raw_code if isinstance(raw_code, str) else "",
        )
        if failure or session is None:
            limiter.record_failure(client)
            # One generic message for every failure mode: allowlist membership
            # and a wrong access code must be indistinguishable. The reason
            # code only ever reaches the structured log.
            return _error(
                request,
                401,
                "UNAUTHORIZED",
                GENERIC_LOGIN_FAILURE,
                event="login_failed",
                reason=failure or "invalid_credentials",
                client=client,
            )
        limiter.record_success(client)
        csrf = auth.csrf_token(session)
        cookie = auth.cookie_header(session)
        if csrf is None or cookie is None:
            return _error(
                request,
                503,
                "AUTH_UNAVAILABLE",
                "Sign-in is temporarily unavailable",
                event="login_failed",
                reason="session_issue_failed",
                client=client,
            )
        log_safe_event(
            logger,
            logging.INFO,
            "login_succeeded",
            status_code=200,
            request_id=_request_id(request),
            principal=principal_tag(session.email),
            client=client,
        )
        response = web.json_response(
            {
                "email": session.email,
                "csrf_token": csrf,
                "expires_at": session.expires_at,
            }
        )
        response.headers["Set-Cookie"] = cookie
        return response

    async def logout(request: web.Request) -> web.Response:
        session, failure = _protected_write(request, auth)
        if failure is not None:
            return failure
        auth.logout(session)
        log_safe_event(
            logger,
            logging.INFO,
            "logout",
            status_code=204,
            request_id=_request_id(request),
            principal=principal_tag(session.email if session else None),
            client=_client_id(request),
        )
        response = web.Response(status=204)
        response.headers["Set-Cookie"] = auth.clear_cookie_header()
        return response

    async def me(request: web.Request) -> web.Response:
        session, failure = _protected(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(
                request, 401, "UNAUTHORIZED", GENERIC_UNAUTHORIZED, event="auth_rejected"
            )
        csrf = auth.csrf_token(session)
        return web.json_response(
            {"email": session.email, "csrf_token": csrf, "expires_at": session.expires_at}
        )

    async def catalog(request: web.Request) -> web.Response:
        _, failure = _protected(request, auth)
        if failure is not None:
            return failure
        return web.json_response({"cards": copilot.catalog()})

    async def create_objection(request: web.Request) -> web.Response:
        # The counsel gate outranks the feature flag: an operator who enabled
        # the copilot while an approval is unbacked must see the real reason.
        if counsel_block:
            return _error(
                request,
                503,
                "COPILOT_DISABLED",
                "The copilot is disabled until counsel approval is recorded",
                event="copilot_disabled",
                reason="counsel_gate_failed",
            )
        if not copilot_enabled:
            return _error(
                request,
                503,
                "COPILOT_DISABLED",
                "The copilot is disabled until the pilot gates are approved",
                event="copilot_disabled",
                reason="feature_flag_off",
            )
        session, failure = _protected_write(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(
                request, 401, "UNAUTHORIZED", GENERIC_UNAUTHORIZED, event="auth_rejected"
            )
        # Each accepted objection costs a stored run plus an idempotency claim,
        # so an authenticated but runaway client still needs a ceiling.
        allowed, retry_after = write_budget.check(session.session_id)
        if not allowed:
            response = _error(
                request,
                429,
                "RATE_LIMITED",
                "Too many requests. Try again shortly.",
                event="objection_rejected",
                reason="write_budget_exhausted",
                principal=principal_tag(session.email),
                client=_client_id(request),
            )
            response.headers["Retry-After"] = str(retry_after)
            return response
        try:
            payload = await _body(request)
            objection = ObjectionRequest.model_validate(payload)
        except ValidationError as exc:
            return _error(
                request,
                422,
                "VALIDATION_ERROR",
                # Field locations and reasons only. Echoing the submitted value
                # back would reflect caller input into the response for no gain.
                _validation_summary(exc),
                event="objection_rejected",
                reason="validation_error",
                principal=principal_tag(session.email),
            )
        except ValueError as exc:
            return _error(
                request,
                422,
                "VALIDATION_ERROR",
                str(exc),
                event="objection_rejected",
                reason="invalid_body",
                principal=principal_tag(session.email),
            )
        key = request.headers.get("Idempotency-Key", "").strip()
        if not key or len(key) > 128:
            return _error(
                request,
                400,
                "IDEMPOTENCY_REQUIRED",
                "An Idempotency-Key header is required",
                event="objection_rejected",
                reason="idempotency_key_required",
                principal=principal_tag(session.email),
            )
        request_hash = hashlib.sha256(
            json.dumps(objection.model_dump(mode="json"), sort_keys=True).encode("utf-8")
        ).hexdigest()
        # The claim lives in the store, not in this process, so a retry that
        # lands on another instance still replays the original run instead of
        # creating a second one.
        state, replay_run_id = await store.reserve_idempotency(
            session.email, key, request_hash
        )
        if state == "conflict":
            return _error(
                request,
                409,
                "IDEMPOTENCY_CONFLICT",
                "The idempotency key was reused with a different request",
                event="objection_rejected",
                reason="idempotency_conflict",
                principal=principal_tag(session.email),
            )
        if state == "pending":
            return _error(
                request,
                409,
                "IDEMPOTENCY_IN_PROGRESS",
                "An earlier request with this key is still running; retry shortly",
                event="objection_rejected",
                reason="idempotency_pending",
                principal=principal_tag(session.email),
            )
        if state == "replay" and replay_run_id is not None:
            previous = await store.get_run(session.email, replay_run_id)
            if previous is None:
                return _error(
                    request,
                    409,
                    "IDEMPOTENCY_CONFLICT",
                    "The original run is unavailable",
                    event="objection_rejected",
                    reason="original_run_unavailable",
                    principal=principal_tag(session.email),
                )
            log_safe_event(
                logger,
                logging.INFO,
                "objection_replayed",
                status_code=202,
                request_id=_request_id(request),
                principal=principal_tag(session.email),
            )
            _log_pilot_outcome(request, session.email, outcome="replayed")
            response = web.json_response(previous, status=202)
            response.headers["Idempotent-Replay"] = "true"
            return response
        try:
            result = copilot.respond(objection)
        except UnsupportedObjectionError as exc:
            # Release the claim so a corrected retry is not blocked by the
            # request that could not produce a run.
            await _release_idempotency(store, session.email, key)
            _log_pilot_outcome(request, session.email, outcome="no_card_matched")
            return _error(
                request,
                422,
                "UNSUPPORTED_OBJECTION",
                str(exc),
                event="objection_rejected",
                reason="no_approved_card",
                principal=principal_tag(session.email),
            )
        saved = result.model_dump(mode="json")
        try:
            await store.save_run(session.email, saved)
            await store.bind_idempotency(session.email, key, result.run_id)
        except PilotStoreConflictError as exc:
            await _release_idempotency(store, session.email, key)
            return _error(
                request,
                409,
                "IDEMPOTENCY_CONFLICT",
                "The request conflicted with a stored run",
                event="objection_rejected",
                reason="run_conflict",
                principal=principal_tag(session.email),
                error_type=type(exc).__name__,
            )
        except KeyError:
            log_safe_event(
                logger,
                logging.WARNING,
                "idempotency_claim_lost",
                status_code=202,
                request_id=_request_id(request),
                principal=principal_tag(session.email),
                reason="claim_missing_before_bind",
            )
        log_safe_event(
            logger,
            logging.INFO,
            "objection_created",
            status_code=202,
            request_id=_request_id(request),
            principal=principal_tag(session.email),
        )
        _log_pilot_outcome(
            request,
            session.email,
            outcome=_pilot_outcome(result),
            objection_id=result.classification.objection_id or "none",
            match_method=result.classification.match_method,
        )
        response = web.json_response(saved, status=202)
        response.headers["Location"] = f"/v1/objections/{result.run_id}"
        response.headers["Idempotent-Replay"] = "false"
        return response

    async def get_objection(request: web.Request) -> web.Response:
        session, failure = _protected(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(
                request, 401, "UNAUTHORIZED", GENERIC_UNAUTHORIZED, event="auth_rejected"
            )
        run_id = request.match_info["run_id"]
        payload = await store.get_run(session.email, run_id)
        if payload is None:
            return _error(
                request,
                404,
                "NOT_FOUND",
                "Objection run not found",
                event="objection_read",
                reason="run_not_found",
                principal=principal_tag(session.email),
            )
        log_safe_event(
            logger,
            logging.INFO,
            "objection_read",
            status_code=200,
            request_id=_request_id(request),
            principal=principal_tag(session.email),
        )
        return web.json_response(payload)

    async def history(request: web.Request) -> web.Response:
        session, failure = _protected(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(
                request, 401, "UNAUTHORIZED", GENERIC_UNAUTHORIZED, event="auth_rejected"
            )
        try:
            limit = min(max(int(request.query.get("limit", "25")), 1), 50)
        except ValueError:
            limit = 25
        items = await store.list_runs(session.email, limit)
        summary = [
            {
                "run_id": item["run_id"],
                "status": item["status"],
                "objection_id": item["classification"]["objection_id"],
                "created_at": item.get("created_at"),
            }
            for item in items
        ]
        return web.json_response({"items": summary})

    async def export_account(request: web.Request) -> web.Response:
        """Art. 15 access: everything held about the signed-in subject.

        Scoped to `session.email` alone. There is no way to ask for anyone
        else's data, which is the property that makes this safe to expose.
        """
        session, failure = _protected(request, auth)
        if failure is not None:
            return failure
        if session is None:  # pragma: no cover - _protected returns one or the other
            return _error(
                request, 401, "UNAUTHORIZED", GENERIC_UNAUTHORIZED, event="auth_rejected"
            )
        runs = await store.list_runs(session.email, limit=200)
        feedback = await store.list_feedback(session.email, limit=200)
        log_safe_event(
            logger,
            logging.INFO,
            "account_data_exported",
            status_code=200,
            request_id=_request_id(request),
            principal=principal_tag(session.email),
        )
        return web.json_response(
            {
                "email": session.email,
                "retention_days": store.retention_days,
                "runs": runs,
                "feedback": feedback,
            }
        )

    async def delete_account(request: web.Request) -> web.Response:
        """Art. 17 erasure: delete every run, feedback item and open claim.

        Requires CSRF, is irreversible, and ends the session so a stolen cookie
        cannot be used immediately afterwards. The response reports a count
        only, never the deleted content.
        """
        session, failure = _protected_write(request, auth)
        if failure is not None:
            return failure
        if session is None:  # pragma: no cover - _protected_write returns one or the other
            return _error(
                request, 401, "UNAUTHORIZED", GENERIC_UNAUTHORIZED, event="auth_rejected"
            )
        deleted = await store.delete_user(session.email)
        auth.logout(session)
        log_safe_event(
            logger,
            logging.INFO,
            "account_data_erased",
            status_code=200,
            request_id=_request_id(request),
            principal=principal_tag(session.email),
            record_count=deleted,
        )
        response = web.json_response({"deleted_runs": deleted, "status": "erased"})
        response.del_cookie("pilot_session", path="/")
        return response

    async def feedback(request: web.Request) -> web.Response:
        session, failure = _protected_write(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(
                request, 401, "UNAUTHORIZED", GENERIC_UNAUTHORIZED, event="auth_rejected"
            )
        run_id = request.match_info["run_id"]
        if await store.get_run(session.email, run_id) is None:
            return _error(
                request,
                404,
                "NOT_FOUND",
                "Objection run not found",
                event="feedback_rejected",
                reason="run_not_found",
                principal=principal_tag(session.email),
            )
        try:
            data = await _body(request)
            value = FeedbackRequest.model_validate(data)
        except ValidationError as exc:
            return _error(
                request,
                422,
                "VALIDATION_ERROR",
                _validation_summary(exc),
                event="feedback_rejected",
                reason="validation_error",
                principal=principal_tag(session.email),
            )
        except ValueError as exc:
            return _error(
                request,
                422,
                "VALIDATION_ERROR",
                str(exc),
                event="feedback_rejected",
                reason="invalid_body",
                principal=principal_tag(session.email),
            )
        try:
            feedback_id = await store.save_feedback(
                session.email,
                run_id,
                value.model_dump(mode="json"),
            )
        except KeyError:
            # The run was purged or deleted between the existence check and this
            # write, so the store reports the parent as gone.
            return _error(
                request,
                404,
                "NOT_FOUND",
                "Objection run not found",
                event="feedback_rejected",
                reason="run_not_found",
                principal=principal_tag(session.email),
            )
        except PilotStoreConflictError as exc:
            return _error(
                request,
                409,
                "RUN_CONFLICT",
                "The request conflicted with stored data",
                event="feedback_rejected",
                reason="run_conflict",
                principal=principal_tag(session.email),
                error_type=type(exc).__name__,
            )
        log_safe_event(
            logger,
            logging.INFO,
            "feedback_recorded",
            status_code=201,
            request_id=_request_id(request),
            principal=principal_tag(session.email),
        )
        return web.json_response({"feedback_id": feedback_id, "run_id": run_id}, status=201)

    async def index(request: web.Request) -> web.StreamResponse:
        if not request.app[DEMO_MODE_KEY]:
            return web.FileResponse(WEB_ROOT / "index.html")
        page = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
        banner = (
            '<p id="demo-banner" class="demo-banner" role="status">'
            f"{html.escape(DEMO_BANNER)}</p>"
        )
        marker = "<body>"
        found = page.lower().find(marker)
        if found == -1:
            page = banner + page
        else:
            end = found + len(marker)
            page = page[:end] + banner + page[end:]
        response = web.Response(text=page, content_type="text/html", charset="utf-8")
        if DEMO_COOKIE_KEY in request.app:
            response.headers["Set-Cookie"] = request.app[DEMO_COOKIE_KEY]
        return response

    async def static_file(request: web.Request) -> web.StreamResponse:
        filename = request.match_info["filename"]
        if filename not in {"app.js", "styles.css"}:
            return _error(request, 404, "NOT_FOUND", "File not found", event="static_not_found")
        return web.FileResponse(WEB_ROOT / filename)

    async def not_found(request: web.Request) -> web.StreamResponse:
        """Last-resort handler so every response is JSON with a request id."""
        return _error(
            request,
            404,
            "NOT_FOUND",
            "The requested resource does not exist",
            event="route_not_found",
            reason="no_route",
        )

    app = web.Application(
        middlewares=[security_middleware],
        client_max_size=MAX_BODY_BYTES,
    )
    app[AUTH_KEY] = auth
    app[STORE_KEY] = store
    app[RATE_LIMITER_KEY] = limiter
    app[DEMO_MODE_KEY] = demo_mode
    if demo_cookie is not None:
        app[DEMO_COOKIE_KEY] = demo_cookie
    app.router.add_get("/healthz", healthz)
    app.router.add_get("/readyz", readyz)
    app.router.add_get("/v1/health", legacy_health)
    app.router.add_post("/v1/auth/login", login)
    app.router.add_post("/v1/auth/logout", logout)
    app.router.add_get("/v1/auth/me", me)
    app.router.add_get("/v1/catalog", catalog)
    app.router.add_post("/v1/objections", create_objection)
    app.router.add_get("/v1/objections", history)
    app.router.add_get("/v1/objections/{run_id}", get_objection)
    app.router.add_post("/v1/objections/{run_id}/feedback", feedback)
    # Data-subject rights, served to the subject themselves. Self-service is the
    # point: honouring an Art. 15/17 request should not require database access
    # and a redeploy, and it should leave an audit trail when it happens.
    app.router.add_get("/v1/account/export", export_account)
    app.router.add_delete("/v1/account", delete_account)
    app.router.add_get("/", index)
    app.router.add_get("/{filename}", static_file)
    # Registered last: any path the API above does not claim gets the same
    # JSON envelope, security headers and request id as every other response.
    app.router.add_route("*", "/{unmatched:.*}", not_found)

    # The retention task handle lives in a closure list rather than on the
    # application: aiohttp deprecates mutating app state after startup, and
    # cleanup needs the exact task that startup created.
    background: list[asyncio.Task] = []

    async def start_store(_: web.Application) -> None:
        await store.start()
        background.append(asyncio.create_task(_retention_loop(store)))

    async def stop_store(_: web.Application) -> None:
        for task in background:
            task.cancel()
        for task in background:
            with suppress(asyncio.CancelledError):
                await task
        background.clear()
        await store.close()

    app.on_startup.append(start_store)
    app.on_cleanup.append(stop_store)
    return app


async def _retention_loop(store: Any) -> None:
    """Purge out-of-retention rows on a timer, not only at process start.

    A deployment can run for months without restarting, so a startup-only purge
    makes the retention window a claim rather than a control. Failures are
    logged and retried on the next tick: maintenance must never take the pilot
    down, and a silent failure would be worse than a noisy one.
    """
    interval = _maintenance_interval_seconds()
    while True:
        await asyncio.sleep(interval)
        try:
            report = await store.run_maintenance_once()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log_safe_event(
                logger,
                logging.WARNING,
                "retention_purge_failed",
                status_code=200,
                reason="maintenance_error",
                error_type=type(exc).__name__,
            )
            continue
        if report.purged_runs:
            log_safe_event(
                logger,
                logging.INFO,
                "retention_purge",
                status_code=200,
                record_count=report.purged_runs,
            )


def _maintenance_interval_seconds() -> int:
    """How often retention runs, clamped to a sane band from the environment."""
    raw = os.environ.get("PILOT_MAINTENANCE_INTERVAL_SECONDS", "").strip()
    try:
        value = int(raw) if raw else 21_600
    except ValueError:
        value = 21_600
    return max(300, min(value, 86_400))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="agentic-gtm-copilot")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Loopback demo: in-memory store, no login, copilot on for this process",
    )
    if argv is None:
        argv = sys.argv[1:]
    args = parser.parse_args(argv)
    demo = bool(args.demo) or env_flag("AGTM_DEMO", False)
    host = os.environ.get("HOST", "127.0.0.1")
    if demo and not _is_loopback(host):
        print(
            "Demo mode refuses a non-loopback bind. "
            "HOST must be 127.0.0.1, localhost, or ::1.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    configure_stdout(os.environ.get("LOG_LEVEL", "INFO"), sys.stdout)
    web.run_app(
        create_app(demo=demo),
        host=host,
        port=int(os.environ.get("PORT", "8080")),
    )


if __name__ == "__main__":
    main()
