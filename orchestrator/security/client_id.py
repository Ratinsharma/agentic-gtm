"""Client identity for rate limiting, shared by every server in the repo.

Why this module exists
----------------------
Rate limiting needs a stable key per caller. Getting that key wrong is a
correctness bug in both directions:

* Always using the socket peer collapses every caller behind a reverse proxy
  into one bucket, so a handful of bad passwords from one person locks out
  everyone. That is how a five-person pilot takes itself offline.
* Always trusting ``X-Forwarded-For`` lets any client pick its own bucket by
  forging a header, which makes the limiter decorative.

So the peer address is authoritative by default, and the forwarded header is
consulted **only** when the peer is inside a range the operator has explicitly
declared trusted via ``PILOT_TRUSTED_PROXY_CIDRS``. Unset means untrusted, which
is the safe direction: the cost is a shared bucket behind a proxy, not an open
bypass. Setting the variable is a deployment fact the operator must own.
"""
from __future__ import annotations

import hashlib
import ipaddress
import logging
import os
from typing import Any, Iterable, Sequence

logger = logging.getLogger(__name__)

TRUSTED_PROXY_ENV = "PILOT_TRUSTED_PROXY_CIDRS"


def _parse_networks(raw: str) -> tuple[Any, ...]:
    """Parse a comma- or semicolon-separated CIDR list, skipping bad entries.

    A malformed entry is logged and dropped rather than trusted or fatal: one
    typo should not take a deployment down, but it must not silently widen
    trust either.
    """
    networks: list[Any] = []
    for candidate in raw.replace(";", ",").split(","):
        token = candidate.strip()
        if not token:
            continue
        try:
            networks.append(ipaddress.ip_network(token, strict=False))
        except ValueError:
            logger.warning(
                "ignoring invalid trusted-proxy CIDR in %s", TRUSTED_PROXY_ENV
            )
    return tuple(networks)


def trusted_proxy_networks(raw: str | None = None) -> tuple[Any, ...]:
    """Trusted proxy networks from the environment, empty when unconfigured."""
    if raw is None:
        raw = os.environ.get(TRUSTED_PROXY_ENV, "")
    if not raw.strip():
        return ()
    return _parse_networks(raw)


def _forwarded_candidate(headers: Any) -> str | None:
    """First parseable address in ``X-Forwarded-For``, or None.

    The left-most entry is the original client when every hop is honest, which
    is exactly the condition the trusted-proxy allowlist is asserting.
    """
    try:
        forwarded = headers.get("X-Forwarded-For", "")
    except Exception:  # pragma: no cover - defensive
        return None
    if not isinstance(forwarded, str):
        return None
    for part in forwarded.split(","):
        token = part.strip()
        if not token:
            continue
        try:
            return str(ipaddress.ip_address(token))
        except ValueError:
            continue
    return None


def client_id(
    request: Any,
    networks: Sequence[Any] | None = None,
) -> str:
    """Return the rate-limit bucket key for one request.

    Prefers the socket peer. When — and only when — the peer is inside a
    configured trusted proxy range, the forwarded client address is used
    instead. Anything unparseable falls back to the peer, so a malformed header
    can never crash or erase a rate-limit key.
    """
    peer = getattr(request, "remote", None)
    if not isinstance(peer, str) or not peer:
        return "unknown"
    allowed = trusted_proxy_networks() if networks is None else tuple(networks)
    if not allowed:
        return peer
    try:
        peer_address = ipaddress.ip_address(peer)
    except ValueError:
        return peer
    if not any(peer_address in network for network in allowed):
        return peer
    candidate = _forwarded_candidate(getattr(request, "headers", {}))
    return candidate or peer


def token_fingerprint(token: str) -> str:
    """Non-reversible bucket key for a bearer credential.

    Used only when there is no usable peer address (a proxy that hides it). The
    raw credential must never become a map key or a log field.
    """
    return f"token:{hashlib.sha256(str(token).encode('utf-8')).hexdigest()[:16]}"


def client_id_for_server(
    request: Any,
    networks: Iterable[Any] | None = None,
) -> str:
    """Bucket key for a server that may sit behind a proxy with no peer address.

    Falls back to the credential fingerprint so two callers sharing one proxy
    still receive separate budgets without the secret being stored.
    """
    resolved = client_id(request, tuple(networks) if networks is not None else None)
    if resolved != "unknown":
        return f"peer:{resolved}"
    headers = getattr(request, "headers", {})
    try:
        auth = headers.get("Authorization", "")
    except Exception:  # pragma: no cover - defensive
        auth = ""
    if isinstance(auth, str) and auth.startswith("Bearer "):
        return token_fingerprint(auth[len("Bearer "):])
    return "anonymous"
