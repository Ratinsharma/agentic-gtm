"""Small sliding-window limiters used to bound cost and availability risk.

Two distinct needs, one implementation:

* A **global login-failure ceiling**. Per-client throttling is defeated by
  rotating source addresses against a single shared access code, so there also
  has to be a process-wide budget. The point is not to lock out a real user
  (the per-client limiter already does that with a precise reason) but to stop
  an unbounded guessing run from becoming unbounded work.
* A **per-session write budget**. Every objection writes a run plus an
  idempotency claim, so an authenticated but runaway client can still consume
  storage without limit.

Both are intentionally simple: fixed window over timestamps, bounded memory,
fail-safe arithmetic. They are process-local, which is correct for a
single-instance private pilot and documented as such.
"""
from __future__ import annotations

import math
import os
import time
from typing import Callable


class SlidingWindowLimiter:
    """Allow `limit` events per `window_seconds`, per key, with a bounded map.

    `retry_after` is returned so a caller can send a real `Retry-After` header
    instead of leaving the client to guess when it may retry.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: int,
        *,
        max_keys: int = 10_000,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.limit = max(1, int(limit))
        self.window_seconds = max(1, int(window_seconds))
        self.max_keys = max(1, int(max_keys))
        self._clock = clock or time.monotonic
        self._events: dict[str, list[float]] = {}

    def check(self, key: str) -> tuple[bool, int]:
        """Record one event for `key`; return `(allowed, retry_after_seconds)`.

        A *blocked* event is deliberately not recorded. Appending it would let
        a client extend its own lockout indefinitely by continuing to hammer,
        and would mean a blocked caller could delay its own recovery by
        precisely the behaviour the limiter is meant to stop.
        """
        now = self._clock()
        floor = now - self.window_seconds
        hits = [stamp for stamp in self._events.get(key, ()) if stamp > floor]
        if len(hits) >= self.limit:
            self._events[key] = hits
            retry_after = math.ceil(hits[0] + self.window_seconds - now)
            return False, max(1, retry_after)
        hits.append(now)
        self._events[key] = hits
        self._evict(floor)
        return True, 0

    def remaining(self, key: str) -> int:
        """How many events `key` may still make in the current window."""
        floor = self._clock() - self.window_seconds
        hits = [stamp for stamp in self._events.get(key, ()) if stamp > floor]
        return max(0, self.limit - len(hits))

    def reset(self, key: str) -> None:
        """Forget a key, e.g. after a successful login cleared its failures."""
        self._events.pop(key, None)

    def _evict(self, floor: float) -> None:
        """Drop fully expired keys once the map grows past its bound.

        Without this a hostile client could insert one key per request and grow
        the map without limit, turning a rate limiter into a memory leak.
        """
        if len(self._events) <= self.max_keys:
            return
        self._events = {
            key: stamps
            for key, stamps in self._events.items()
            if any(stamp > floor for stamp in stamps)
        }
        if len(self._events) > self.max_keys:
            # Still oversized: drop the oldest half rather than guess.
            ordered = sorted(self._events.items(), key=lambda item: item[1][-1])
            self._events = dict(ordered[len(ordered) // 2 :])


def from_env(
    name: str,
    default_limit: int,
    default_window: int,
    *,
    clock: Callable[[], float] | None = None,
) -> SlidingWindowLimiter:
    """Build a limiter from ``name`` and ``name_LIMIT`` / ``name_WINDOW``.

    Invalid values fall back to the defaults rather than disabling the limit:
    a typo in a config variable must never remove a control.
    """

    def _int(suffix: str, fallback: int, low: int, high: int) -> int:
        raw = os.environ.get(f"{name}_{suffix}", "").strip()
        try:
            value = int(raw) if raw else fallback
        except ValueError:
            value = fallback
        return max(low, min(value, high))

    return SlidingWindowLimiter(
        _int("LIMIT", default_limit, 1, 1_000_000),
        _int("WINDOW", default_window, 1, 86_400),
        clock=clock,
    )
