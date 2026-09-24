"""Render entrypoint for the keyboard-first Objection Copilot."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from pathlib import Path
from typing import Any

from aiohttp import web
from pydantic import ValidationError

from orchestrator.objection_copilot import (
    FeedbackRequest,
    ObjectionCopilot,
    ObjectionRequest,
    UnsupportedObjectionError,
)
from orchestrator.pilot_auth import PilotAuth, Session
from orchestrator.pilot_store import PilotStore

logger = logging.getLogger(__name__)
WEB_ROOT = Path(__file__).resolve().parents[1] / "web"


def _request_id(request: web.Request) -> str:
    return request.headers.get("X-Request-ID", str(uuid.uuid4()))[:100]


def _error(
    request: web.Request,
    status: int,
    code: str,
    message: str,
) -> web.Response:
    response = web.json_response(
        {"code": code, "message": message, "request_id": _request_id(request)},
        status=status,
    )
    response.headers["X-Request-ID"] = _request_id(request)
    return response


def _session(request: web.Request, auth: PilotAuth) -> Session | None:
    return auth.session_from_cookie(request.headers.get("Cookie"))


def _protected(request: web.Request, auth: PilotAuth) -> tuple[Session | None, web.Response | None]:
    session = _session(request, auth)
    if session is None:
        return None, _error(request, 401, "UNAUTHORIZED", "Sign in to use the pilot")
    return session, None


def _protected_write(
    request: web.Request, auth: PilotAuth
) -> tuple[Session | None, web.Response | None]:
    session, failure = _protected(request, auth)
    if failure is not None:
        return None, failure
    csrf = request.headers.get("X-CSRF-Token")
    if not auth.csrf_valid(session, csrf):
        return None, _error(request, 403, "CSRF_INVALID", "A valid CSRF token is required")
    return session, None


async def _body(request: web.Request) -> dict[str, Any]:
    try:
        raw = await request.text()
        if len(raw.encode("utf-8")) > 16_384:
            raise ValueError("body too large")
        value = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
        raise ValueError("Request body must be valid JSON and no larger than 16KB") from exc
    if not isinstance(value, dict):
        raise ValueError("Request body must be a JSON object")
    return value


def _enabled() -> bool:
    return os.environ.get("OBJECTION_COPILOT_ENABLED", "true").lower() not in {"0", "false", "no"}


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
    return response


def create_app(
    copilot: ObjectionCopilot | None = None,
    auth: PilotAuth | None = None,
    store: PilotStore | None = None,
) -> web.Application:
    copilot = copilot or ObjectionCopilot()
    auth = auth or PilotAuth()
    store = store or PilotStore()
    idempotency: dict[tuple[str, str], tuple[str, str]] = {}

    @web.middleware
    async def security_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
        response = await handler(request)
        return _security_headers(response)

    async def healthz(request: web.Request) -> web.Response:
        if not _enabled():
            return web.json_response(
                {"status": "disabled", "service": "objection-copilot"},
                status=503,
            )
        return web.json_response({"status": "ok", "service": "objection-copilot"})

    async def login(request: web.Request) -> web.Response:
        try:
            data = await _body(request)
        except ValueError as exc:
            return _error(request, 400, "INVALID_JSON", str(exc))
        session, failure = auth.login(str(data.get("email", "")), str(data.get("access_code", "")))
        if failure or session is None:
            return _error(request, 401, "UNAUTHORIZED", failure or "Invalid credentials")
        response = web.json_response(
            {
                "email": session.email,
                "csrf_token": session.csrf_token,
                "expires_at": session.expires_at,
            }
        )
        response.headers["Set-Cookie"] = auth.cookie_header(session)
        return response

    async def logout(request: web.Request) -> web.Response:
        session, failure = _protected_write(request, auth)
        if failure is not None:
            return failure
        response = web.Response(status=204)
        response.headers["Set-Cookie"] = auth.clear_cookie_header()
        return response

    async def me(request: web.Request) -> web.Response:
        session, failure = _protected(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(request, 401, "UNAUTHORIZED", "Sign in to use the pilot")
        return web.json_response({"email": session.email})

    async def catalog(request: web.Request) -> web.Response:
        _, failure = _protected(request, auth)
        if failure is not None:
            return failure
        return web.json_response({"cards": copilot.catalog()})

    async def create_objection(request: web.Request) -> web.Response:
        if not _enabled():
            return _error(
                request,
                503,
                "COPILOT_DISABLED",
                "The copilot is disabled until the pilot gates are approved",
            )
        session, failure = _protected_write(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(request, 401, "UNAUTHORIZED", "Sign in to use the pilot")
        try:
            payload = await _body(request)
            objection = ObjectionRequest.model_validate(payload)
        except ValidationError as exc:
            return _error(request, 422, "VALIDATION_ERROR", exc.json())
        except ValueError as exc:
            return _error(request, 422, "VALIDATION_ERROR", str(exc))
        key = request.headers.get("Idempotency-Key", "").strip()
        if not key or len(key) > 128:
            return _error(
                request,
                400,
                "IDEMPOTENCY_REQUIRED",
                "An Idempotency-Key header is required",
            )
        request_hash = hashlib.sha256(
            json.dumps(objection.model_dump(mode="json"), sort_keys=True).encode("utf-8")
        ).hexdigest()
        replay_key = (session.email, key)
        if replay_key in idempotency:
            previous_run_id, previous_hash = idempotency[replay_key]
            if previous_hash != request_hash:
                return _error(
                    request,
                    409,
                    "IDEMPOTENCY_CONFLICT",
                    "The idempotency key was reused with a different request",
                )
            previous = await store.get_run(session.email, previous_run_id)
            if previous is None:
                return _error(
                    request,
                    409,
                    "IDEMPOTENCY_CONFLICT",
                    "The original run is unavailable",
                )
            response = web.json_response(previous, status=202)
            response.headers["Idempotent-Replay"] = "true"
            return response
        try:
            result = copilot.respond(objection)
        except UnsupportedObjectionError as exc:
            return _error(request, 422, "UNSUPPORTED_OBJECTION", str(exc))
        saved = result.model_dump(mode="json")
        await store.save_run(session.email, saved)
        idempotency[replay_key] = (result.run_id, request_hash)
        response = web.json_response(saved, status=202)
        response.headers["Location"] = f"/v1/objections/{result.run_id}"
        response.headers["Idempotent-Replay"] = "false"
        return response

    async def get_objection(request: web.Request) -> web.Response:
        session, failure = _protected(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(request, 401, "UNAUTHORIZED", "Sign in to use the pilot")
        run_id = request.match_info["run_id"]
        payload = await store.get_run(session.email, run_id)
        if payload is None:
            return _error(request, 404, "NOT_FOUND", "Objection run not found")
        return web.json_response(payload)

    async def history(request: web.Request) -> web.Response:
        session, failure = _protected(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(request, 401, "UNAUTHORIZED", "Sign in to use the pilot")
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

    async def feedback(request: web.Request) -> web.Response:
        session, failure = _protected_write(request, auth)
        if failure is not None:
            return failure
        if session is None:
            return _error(request, 401, "UNAUTHORIZED", "Sign in to use the pilot")
        run_id = request.match_info["run_id"]
        if await store.get_run(session.email, run_id) is None:
            return _error(request, 404, "NOT_FOUND", "Objection run not found")
        try:
            data = await _body(request)
            value = FeedbackRequest.model_validate(data)
        except ValidationError as exc:
            return _error(request, 422, "VALIDATION_ERROR", exc.json())
        except ValueError as exc:
            return _error(request, 422, "VALIDATION_ERROR", str(exc))
        feedback_id = await store.save_feedback(
            session.email,
            run_id,
            value.model_dump(mode="json"),
        )
        return web.json_response({"feedback_id": feedback_id, "run_id": run_id}, status=201)

    async def index(request: web.Request) -> web.StreamResponse:
        return web.FileResponse(WEB_ROOT / "index.html")

    async def static_file(request: web.Request) -> web.StreamResponse:
        filename = request.match_info["filename"]
        if filename not in {"app.js", "styles.css"}:
            return _error(request, 404, "NOT_FOUND", "File not found")
        return web.FileResponse(WEB_ROOT / filename)

    app = web.Application(middlewares=[security_middleware], client_max_size=16 * 1024)
    app.router.add_get("/healthz", healthz)
    app.router.add_get("/v1/health", healthz)
    app.router.add_post("/v1/auth/login", login)
    app.router.add_post("/v1/auth/logout", logout)
    app.router.add_get("/v1/auth/me", me)
    app.router.add_get("/v1/catalog", catalog)
    app.router.add_post("/v1/objections", create_objection)
    app.router.add_get("/v1/objections", history)
    app.router.add_get("/v1/objections/{run_id}", get_objection)
    app.router.add_post("/v1/objections/{run_id}/feedback", feedback)
    app.router.add_get("/", index)
    app.router.add_get("/{filename}", static_file)

    async def start_store(_: web.Application) -> None:
        await store.start()

    async def close_store(_: web.Application) -> None:
        await store.close()

    app.on_startup.append(start_store)
    app.on_cleanup.append(close_store)
    return app


def main() -> None:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    web.run_app(
        create_app(),
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8080")),
    )


if __name__ == "__main__":
    main()
