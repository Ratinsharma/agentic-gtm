"""Tests for the shared client-identity and sliding-window limiter policies.

These two modules exist because of specific failure modes that are easy to
reintroduce and expensive to discover in production:

* A rate-limit key that collapses every caller behind a proxy into one bucket
  turns a single bad actor into a self-inflicted outage for everyone.
* A rate-limit key taken from a client-controlled header makes the limiter
  decorative.
* A limiter whose map is unbounded is a memory leak, i.e. a denial of service
  that passes every functional test.
"""
from __future__ import annotations

import pytest

from orchestrator.security.client_id import (
    client_id,
    client_id_for_server,
    token_fingerprint,
    trusted_proxy_networks,
)
from orchestrator.security.limits import SlidingWindowLimiter, from_env


class _Request:
    def __init__(self, remote: str | None = None, forwarded: str = "", auth: str = ""):
        self.remote = remote
        self.headers: dict[str, str] = {}
        if forwarded:
            self.headers["X-Forwarded-For"] = forwarded
        if auth:
            self.headers["Authorization"] = auth


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# ------------------------------------------------------- client identity ---


def test_peer_is_authoritative_when_no_proxy_is_configured():
    assert client_id(_Request("10.0.0.1", forwarded="203.0.113.9"), ()) == "10.0.0.1"
    assert client_id(_Request("10.0.0.1", forwarded="203.0.113.9"), None) == "10.0.0.1"


def test_forwarded_header_is_used_only_from_a_trusted_proxy():
    import ipaddress

    networks = (ipaddress.ip_network("10.0.0.0/8"),)
    assert client_id(_Request("10.0.0.1", forwarded="203.0.113.9"), networks) == "203.0.113.9"
    # A peer outside the trusted ranges cannot choose its own bucket.
    assert client_id(_Request("198.51.100.4", forwarded="203.0.113.9"), networks) == "198.51.100.4"


def test_malformed_forwarded_entries_fall_back_instead_of_raising():
    import ipaddress

    networks = (ipaddress.ip_network("10.0.0.0/8"),)
    assert client_id(_Request("10.0.0.1", forwarded="not-an-ip"), networks) == "10.0.0.1"
    assert (
        client_id(_Request("10.0.0.1", forwarded="garbage, 203.0.113.9"), networks)
        == "203.0.113.9"
    )
    assert client_id(_Request("10.0.0.1", forwarded=""), networks) == "10.0.0.1"


def test_ipv6_peers_and_forwards_are_handled():
    import ipaddress

    networks = (ipaddress.ip_network("2001:db8::/32"),)
    request = _Request("2001:db8::1", forwarded="2001:db8:aaaa::5")
    assert client_id(request, networks) == "2001:db8:aaaa::5"


def test_a_non_address_peer_is_returned_verbatim():
    assert client_id(_Request("unix-socket"), ()) == "unix-socket"
    assert client_id(_Request(None), ()) == "unknown"


def test_trusted_networks_parsing_is_defensive(monkeypatch):
    assert trusted_proxy_networks("") == ()
    assert trusted_proxy_networks("   ") == ()
    assert len(trusted_proxy_networks("10.0.0.0/8, 192.168.0.0/16")) == 2
    assert len(trusted_proxy_networks("10.0.0.0/8; 192.168.0.0/16")) == 2
    # A typo is dropped, not fatal, and does not widen trust to everything.
    assert trusted_proxy_networks("nonsense") == ()
    assert len(trusted_proxy_networks("nonsense,10.0.0.0/8")) == 1
    monkeypatch.setenv("PILOT_TRUSTED_PROXY_CIDRS", "10.0.0.0/8")
    assert len(trusted_proxy_networks()) == 1


def test_credential_is_never_used_raw_as_a_bucket_key():
    fingerprint = token_fingerprint("super-secret-token")
    assert "super-secret-token" not in fingerprint
    assert fingerprint == token_fingerprint("super-secret-token")
    assert fingerprint != token_fingerprint("another-token")


def test_server_caller_id_prefers_peer_then_falls_back_to_fingerprint():
    assert client_id_for_server(_Request("10.0.0.1"), ()) == "peer:10.0.0.1"
    # No peer and no credential: one shared bucket, which is the safe direction.
    assert client_id_for_server(_Request(None), ()) == "anonymous"
    with_token = client_id_for_server(_Request(None, auth="Bearer abc123"), ())
    assert with_token.startswith("token:")
    assert "abc123" not in with_token


def test_caller_id_survives_a_request_object_that_raises_on_headers():
    class _Hostile:
        remote = "10.0.0.1"

        @property
        def headers(self):
            raise RuntimeError("no headers here")

    assert client_id(_Hostile(), ()) == "10.0.0.1"
    assert client_id_for_server(_Hostile(), ()).startswith("peer:")


# ------------------------------------------------------------- limiters -----


def test_limiter_allows_up_to_the_limit_then_blocks_with_retry_after():
    clock = _Clock()
    limiter = SlidingWindowLimiter(3, 60, clock=clock)
    for _ in range(3):
        assert limiter.check("a") == (True, 0)
    limited, retry_after = limiter.check("a")
    assert limited is False
    assert 1 <= retry_after <= 60


def test_limiter_is_per_key():
    limiter = SlidingWindowLimiter(1, 60, clock=_Clock())
    assert limiter.check("noisy") == (True, 0)
    assert limiter.check("noisy")[0] is False
    assert limiter.check("quiet") == (True, 0)


def test_limiter_window_slides_rather_than_resets():
    clock = _Clock()
    limiter = SlidingWindowLimiter(2, 10, clock=clock)
    limiter.check("a")
    clock.advance(6)
    limiter.check("a")
    assert limiter.check("a")[0] is False
    # The first hit ages out, freeing exactly one slot.
    clock.advance(5)
    assert limiter.check("a")[0] is True


def test_hammering_does_not_extend_your_own_lockout():
    """A blocked caller must not be able to hold its own lockout open."""
    clock = _Clock()
    limiter = SlidingWindowLimiter(2, 10, clock=clock)
    limiter.check("a")
    limiter.check("a")
    # Blocked for the rest of the window, and blocked requests are not recorded,
    # so hammering cannot push the recovery further into the future.
    for _ in range(9):
        assert limiter.check("a")[0] is False
        clock.advance(1)
    clock.advance(1)
    assert limiter.check("a")[0] is True


def test_remaining_and_reset():
    clock = _Clock()
    limiter = SlidingWindowLimiter(3, 60, clock=clock)
    assert limiter.remaining("a") == 3
    limiter.check("a")
    assert limiter.remaining("a") == 2
    limiter.reset("a")
    assert limiter.remaining("a") == 3


def test_limiter_map_stays_bounded_under_key_flooding():
    """One key per request must not become an unbounded map."""
    clock = _Clock()
    limiter = SlidingWindowLimiter(5, 60, max_keys=50, clock=clock)
    for index in range(5_000):
        limiter.check(f"key-{index}")
    assert len(limiter._events) <= 50


def test_from_env_reads_limits_and_survives_bad_config(monkeypatch):
    monkeypatch.setenv("TEST_LIMITER_LIMIT", "7")
    monkeypatch.setenv("TEST_LIMITER_WINDOW", "30")
    limiter = from_env("TEST_LIMITER", 50, 600)
    assert (limiter.limit, limiter.window_seconds) == (7, 30)

    # A typo must never silently remove the control.
    monkeypatch.setenv("TEST_LIMITER_LIMIT", "not-a-number")
    monkeypatch.delenv("TEST_LIMITER_WINDOW")
    fallback = from_env("TEST_LIMITER", 50, 600)
    assert (fallback.limit, fallback.window_seconds) == (50, 600)

    # Absurd values are clamped rather than trusted.
    monkeypatch.setenv("TEST_LIMITER_LIMIT", "0")
    monkeypatch.setenv("TEST_LIMITER_WINDOW", "99999999")
    clamped = from_env("TEST_LIMITER", 50, 600)
    assert clamped.limit >= 1
    assert clamped.window_seconds <= 86_400


@pytest.mark.parametrize("limit,window", [(0, 0), (-5, -5)])
def test_limiter_construction_never_yields_a_useless_limit(limit, window):
    limiter = SlidingWindowLimiter(limit, window, clock=_Clock())
    assert limiter.limit >= 1
    assert limiter.window_seconds >= 1
    assert limiter.check("a")[0] is True
