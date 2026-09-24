"""Production-ready API server for agentic-gtm swarm control."""
import asyncio
import hmac
import json
import logging
import os
import re
import signal
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from orchestrator.config import load_config
from orchestrator.production_orchestrator import ProductionOrchestrator

logger = logging.getLogger(__name__)

_SECRET_KEY_RE = re.compile(r"key|secret|token|password", re.IGNORECASE)


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: "***" if isinstance(k, str) and _SECRET_KEY_RE.search(k) else _redact(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


class SwarmAPIServer:
    """REST API server for controlling the agentic-gtm swarm."""

    RATE_LIMIT_WINDOW_SECONDS = 60
    RATE_LIMIT_MAX_REQUESTS = 120

    def __init__(self, host: str = "127.0.0.1", port: int = 8080):
        if host not in {"127.0.0.1", "localhost", "::1"} and os.environ.get("ALLOW_PUBLIC_BIND") != "agentic-gtm-render":
            raise ValueError("Public binding requires ALLOW_PUBLIC_BIND=agentic-gtm-render")
        self.host = host
        self.port = port
        self.orchestrator = ProductionOrchestrator()
        self.config = load_config()
        self.start_time = time.time()
        self.request_count = 0
        self._rate_window_start = time.time()
        self._rate_window_count = 0

    def _authorize(self, headers: Any) -> Optional[Dict]:
        expected = os.environ.get("AGENTIC_API_TOKEN")
        auth = headers.get("Authorization", "")
        if not expected or not auth.startswith("Bearer "):
            return {"error": "Unauthorized"}
        if not hmac.compare_digest(auth[len("Bearer "):], expected):
            return {"error": "Unauthorized"}
        return None

    def _rate_limited(self) -> bool:
        now = time.time()
        if now - self._rate_window_start >= self.RATE_LIMIT_WINDOW_SECONDS:
            self._rate_window_start = now
            self._rate_window_count = 0
        self._rate_window_count += 1
        return self._rate_window_count > self.RATE_LIMIT_MAX_REQUESTS

    async def handle_request(self, request: Dict) -> Dict:
        """Handle an API request."""
        self.request_count += 1
        action = request.get("action", "status")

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
        else:
            return {"error": f"Unknown action: {action}"}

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
            return {"error": "query must be a string between 1 and 2000 characters"}
        if not isinstance(market, str) or not 1 <= len(market) <= 80:
            return {"error": "market must be a string between 1 and 80 characters"}

        result = await self.orchestrator.run_swarm(query, market)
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
        handler.setFormatter(logging.Formatter("%(message)s"))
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
            if self._rate_limited():
                return web.json_response({"error": "Rate limit exceeded"}, status=429)
            return await handler(request)

        async def handle(request):
            try:
                data = await request.json()
            except json.JSONDecodeError:
                return web.json_response({"error": "Invalid JSON body"}, status=400)
            if not isinstance(data, dict):
                return web.json_response({"error": "JSON body must be an object"}, status=400)
            result = await self.handle_request(data)
            return web.json_response(result)

        self._configure_stdout_logging()

        app = web.Application(middlewares=[auth_middleware])
        app.router.add_post('/api/v1/swarm', handle)
        app.router.add_get('/api/v1/health', lambda r: web.json_response(self._health()))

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
