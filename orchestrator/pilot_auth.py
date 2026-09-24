"""Invite-only pilot authentication for the web app."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from http.cookies import SimpleCookie

SESSION_COOKIE = "agentic_gtm_session"
SESSION_TTL_SECONDS = 8 * 60 * 60


@dataclass(frozen=True)
class Session:
    email: str
    csrf_token: str
    expires_at: int


class PilotAuth:
    def __init__(
        self,
        access_code: str | None = None,
        session_secret: str | None = None,
        allowed_emails: str | None = None,
    ):
        self.access_code = access_code or os.environ.get("PILOT_ACCESS_CODE", "")
        self.session_secret = session_secret or os.environ.get("SESSION_SECRET", "")
        raw_emails = (
            allowed_emails
            if allowed_emails is not None
            else os.environ.get("PILOT_EMAILS", "")
        )
        self.allowed_emails = {
            email.strip().casefold()
            for email in raw_emails.split(",")
            if email.strip()
        }

    def configured(self) -> bool:
        return bool(self.access_code and self.session_secret)

    def _sign(self, payload: bytes) -> str:
        signature = hmac.new(
            self.session_secret.encode("utf-8"), payload, hashlib.sha256
        ).digest()
        return base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")

    def _encode(self, session: Session) -> str:
        payload = json.dumps(
            {
                "email": session.email,
                "csrf": session.csrf_token,
                "exp": session.expires_at,
            },
            separators=(",", ":"),
        ).encode("utf-8")
        encoded = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
        return f"{encoded}.{self._sign(payload)}"

    def _decode(self, token: str) -> Session | None:
        try:
            encoded, signature = token.split(".", 1)
            payload = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
            expected = self._sign(payload)
            if not hmac.compare_digest(signature, expected):
                return None
            data = json.loads(payload.decode("utf-8"))
            expires_at = int(data["exp"])
            if expires_at <= int(time.time()):
                return None
            return Session(
                email=str(data["email"]).casefold(),
                csrf_token=str(data["csrf"]),
                expires_at=expires_at,
            )
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            return None

    def login(self, email: str, access_code: str) -> tuple[Session | None, str | None]:
        normalized_email = email.strip().casefold()
        if not self.configured():
            return None, "Pilot authentication is not configured"
        if not normalized_email or "@" not in normalized_email:
            return None, "A valid pilot email is required"
        if self.allowed_emails and normalized_email not in self.allowed_emails:
            return None, "This email is not on the pilot allowlist"
        if not hmac.compare_digest(access_code, self.access_code):
            return None, "Invalid pilot access code"
        session = Session(
            email=normalized_email,
            csrf_token=secrets.token_urlsafe(24),
            expires_at=int(time.time()) + SESSION_TTL_SECONDS,
        )
        return session, None

    def session_from_cookie(self, cookie_header: str | None) -> Session | None:
        if not cookie_header:
            return None
        cookies: SimpleCookie = SimpleCookie()
        try:
            cookies.load(cookie_header)
        except ValueError:
            return None
        morsel = cookies.get(SESSION_COOKIE)
        if morsel is None:
            return None
        return self._decode(morsel.value)

    def cookie_header(self, session: Session) -> str:
        secure = os.environ.get("RENDER", "").lower() in {"1", "true", "yes"}
        return (
            f"{SESSION_COOKIE}={self._encode(session)}; Path=/; HttpOnly; "
            f"SameSite=Strict; Max-Age={SESSION_TTL_SECONDS}"
            + ("; Secure" if secure else "")
        )

    def clear_cookie_header(self) -> str:
        return f"{SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"

    def csrf_valid(self, session: Session | None, provided: str | None) -> bool:
        return bool(
            session
            and provided
            and hmac.compare_digest(session.csrf_token, provided)
        )
