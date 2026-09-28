"""Swarm control API server (legacy JSON action endpoint).

Single-process HTTP wrapper around :class:`ProductionOrchestrator` for the
historical research swarm. It is not the private pilot service: there is no
tenant isolation, no session handling and no rate limiting per client, so it
must stay behind the bearer token and the loopback default bind. Callers get
real 4xx/5xx statuses instead of a 200 with an error body.
"""
import asyncio
import json
import logging
import os
import re
import signal
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from orchestrator.config import load_config
from orchestrator.pilot_auth import constant_time_equals
from orchestrator.production_orchestrator import ProductionOrchestrator
from orchestrator.security.client_id import client_id_for_server
from orchestrator.security.logging import log_safe_event, stdout_formatter

logger = logging.getLogger(__name__)

MAX_BODY_BYTES = 64 * 1024
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
# Public acknowledgement value, not a credential: an operator must set it
# explicitly before the swarm control port may bind a non-loopback address.
PUBLIC_BIND_SENTINEL = "agentic-gtm-render"
DOWNSTREAM_ERROR_STATUS = 502
UPSTREAM_ERROR_PREFIX = "failed"

_SECRET_KEY_RE = re.compile(r"key|secret|token|password", re.IGNORECASE)


class ApiError(Dict[str, Any]):
    """JSON error body that carries the HTTP status the transport must use."""

    status_code: int = 500

    def __init__(self, message: str, status_code: int, **extra: Any) -> None:
        super().__init__({"error": message, **extra})
        self.status_code = status_code


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: "***" if isinstance(k, str) and _SECRET_KEY_RE.search(k) else _redact(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


def _is_loopback(host: str) -> bool:
    return host.strip().casefold() in LOOPBACK_HOSTS


class SwarmAPIServer:
    """REST API server for controlling the agentic-gtm swarm."""

    RATE_LIMIT_WINDOW_SECONDS = 60
    RATE_LIMIT_MAX_REQUESTS = 120

    def __init__(self, host: str = "127.0.0.1", port: int = 8080):
        if not _is_loopback(host) and os.environ.get("ALLOW_PUBLIC_BIND") != PUBLIC_BIND_SENTINEL:
            raise ValueError("Public binding requires ALLOW_PUBLIC_BIND=agentic-gtm-render")
        self.host = host
        self.port = port
        self.orchestrator = ProductionOrchestrator()
        self.config = load_config()
        self.start_time = time.time()
        self.request_count = 0
        # Rate-limit state is per caller. A single shared counter let one noisy
        # caller deny service to every other caller on the instance.
        self._rate_windows: Dict[str, List[float]] = {}

    def _authorize(self, headers: Any) -> Optional[Dict]:
        """Fail closed: no configured token means every request is rejected."""
        expected = os.environ.get("AGENTIC_API_TOKEN", "")
        auth = headers.get("Authorization", "")
        if not expected or not isinstance(auth, str) or not auth.startswith("Bearer "):
            return {"error": "Unauthorized"}
        if not constant_time_equals(auth[len("Bearer "):], expected):
            return {"error": "Unauthorized"}
        return None

    def _caller_id(self, request: Any) -> str:
        """Stable, non-secret identity for rate-limit bucketing.

        Shares the pilot app's policy so a proxied deployment does not collapse
        every caller into one budget here while being handled correctly there.
        Falls back to the credential's digest, never the credential itself.
        """
        return client_id_for_server(request)

    def _rate_limited(self, caller_id: str) -> tuple:
        """Count one request for `caller_id`; return `(limited, retry_after)`.

        `retry_after` is whole seconds, so the caller can send a real
        `Retry-After` header instead of leaving the client to guess.
        """
        now = time.time()
        window_start = now - self.RATE_LIMIT_WINDOW_SECONDS
        hits = [stamp for stamp in self._rate_windows.get(caller_id, []) if stamp > window_start]
        if len(hits) >= self.RATE_LIMIT_MAX_REQUESTS:
            self._rate_windows[caller_id] = hits
            return True, max(1, int(hits[0] + self.RATE_LIMIT_WINDOW_SECONDS - now) + 1)
        hits.append(now)
        self._rate_windows[caller_id] = hits
        # Bound memory: drop callers whose whole window has expired.
        if len(self._rate_windows) > 4096:
            self._rate_windows = {
                key: stamps
                for key, stamps in self._rate_windows.items()
                if any(stamp > window_start for stamp in stamps)
            }
        return False, 0

    @staticmethod
    def status_for(result: Dict) -> int:
        """HTTP status for a handler result: an error body is never a 200."""
        if isinstance(result, ApiError):
            return result.status_code
        if "error" in result:
            # Errors bubbling up from the swarm agents are upstream failures.
            return DOWNSTREAM_ERROR_STATUS if UPSTREAM_ERROR_PREFIX in str(result["error"]) else 400
        return 200

    async def handle_request(self, request: Dict) -> Dict:
        """Handle an API request."""
        self.request_count += 1
        action = request.get("action", "status")

        try:
            if action == "status":
                return self._status()
            elif action == "run_swarm":
                return await self._run_swarm(request)
            elif action == "get_metrics":
                return self._get_metrics()
            elif action == "list_agents":
                return self._list_agents()
            elif action == "health":
                return self._health()
            return ApiError(f"Unknown action: {action}", 400)
        except Exception as exc:  # never surface a stack trace or provider payload
            log_safe_event(
                logger,
                logging.WARNING,
                "swarm_request_failed",
                status_code=500,
                error_type=type(exc).__name__,
            )
            return ApiError("Internal server error", 500)

    def _status(self) -> Dict:
        """Get server status."""
        return {
            "status": "running",
            "uptime_seconds": time.time() - self.start_time,
            "request_count": self.request_count,
            "config": _redact(self.config),
        }

    async def _run_swarm(self, request: Dict) -> Dict:
        """Run a swarm pipeline."""
        query = request.get("query", "EU AI Act compliance tools")
        market = request.get("market", "Ireland")
        if not isinstance(query, str) or not 1 <= len(query) <= 2000:
            return ApiError("query must be a string between 1 and 2000 characters", 400)
        if not isinstance(market, str) or not 1 <= len(market) <= 80:
            return ApiError("market must be a string between 1 and 80 characters", 400)

        result = await self.orchestrator.run_swarm(query, market)
        if isinstance(result, dict) and "error" in result:
            # Downstream agent failure, not a bad request.
            return ApiError(str(result["error"]), DOWNSTREAM_ERROR_STATUS)
        return result

    def _get_metrics(self) -> Dict:
        """Get orchestrator metrics."""
        return {
            "metrics": self.orchestrator.metrics,
            "circuit_breakers": {
                name: cb.state.value for name, cb in self.orchestrator.circuit_breakers.items()
            },
        }

    def _list_agents(self) -> Dict:
        """List available agents."""
        return {
            "agents": list(self.orchestrator.contracts.keys()),
            "count": len(self.orchestrator.contracts),
        }

    def _health(self) -> Dict:
        """Health check."""
        return {
            "status": "healthy",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "uptime_seconds": time.time() - self.start_time,
        }

    @staticmethod
    def _configure_stdout_logging() -> None:
        """Route this module's logs to the current stdout (CLI output + test capture)."""
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(stdout_formatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False

    async def close(self) -> None:
        """Release resources held by the server (orchestrator model router)."""
        orchestrator = getattr(self, "orchestrator", None)
        close = getattr(orchestrator, "close", None)
        if callable(close):
            await close()

    async def start(self):
        """Start the API server; blocks until shutdown, then closes resources."""
        from aiohttp import web

        @web.middleware
        async def auth_middleware(request, handler):
            unauthorized = self._authorize(request.headers)
            if unauthorized is not None:
                return web.json_response(unauthorized, status=401)
            limited, retry_after = self._rate_limited(self._caller_id(request))
            if limited:
                return web.json_response(
                    {"error": "Rate limit exceeded"},
                    status=429,
                    headers={"Retry-After": str(retry_after)},
                )
            return await handler(request)

        async def handle(request):
            try:
                data = await request.json()
            except (json.JSONDecodeError, ValueError):
                return web.json_response({"error": "Invalid JSON body"}, status=400)
            if not isinstance(data, dict):
                return web.json_response({"error": "JSON body must be an object"}, status=400)
            result = await self.handle_request(data)
            return web.json_response(result, status=self.status_for(result))

        self._configure_stdout_logging()

        async def health(request):
            return web.json_response(self._health())

        app = web.Application(middlewares=[auth_middleware], client_max_size=MAX_BODY_BYTES)
        app.router.add_post('/api/v1/swarm', handle)
        app.router.add_get('/api/v1/health', health)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, self.host, self.port)
        await site.start()

        logger.info("Swarm API server running on http://%s:%s", self.host, self.port)

        stop_event = asyncio.Event()
        loop = asyncio.get_running_loop()
        installed_signals = []
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop_event.set)
                installed_signals.append(sig)
            except (NotImplementedError, RuntimeError, ValueError):
                pass

        try:
            await stop_event.wait()
        finally:
            for sig in installed_signals:
                try:
                    loop.remove_signal_handler(sig)
                except (NotImplementedError, RuntimeError, ValueError):
                    pass
            cleanup = getattr(runner, "cleanup", None)
            if callable(cleanup):
                await cleanup()
            await self.close()


async def main():
    """Start the API server."""
    server = SwarmAPIServer(port=8080)
    await server.start()


if __name__ == "__main__":
    asyncio.run(main())
