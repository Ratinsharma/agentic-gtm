"""Production-ready API server for agentic-gtm swarm control."""
import asyncio
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.production_orchestrator import ProductionOrchestrator
from orchestrator.config import load_config


class SwarmAPIServer:
    """REST API server for controlling the agentic-gtm swarm."""
    
    def __init__(self, host: str = "0.0.0.0", port: int = 8080):
        self.host = host
        self.port = port
        self.orchestrator = ProductionOrchestrator()
        self.config = load_config()
        self.start_time = time.time()
        self.request_count = 0
    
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
            "config": self.config,
        }
    
    async def _run_swarm(self, request: Dict) -> Dict:
        """Run a swarm pipeline."""
        query = request.get("query", "EU AI Act compliance tools")
        market = request.get("market", "Ireland")
        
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
            "timestamp": datetime.utcnow().isoformat(),
            "uptime_seconds": time.time() - self.start_time,
        }
    
    async def start(self):
        """Start the API server."""
        from aiohttp import web
        
        async def handle(request):
            data = await request.json()
            result = await self.handle_request(data)
            return web.json_response(result)
        
        app = web.Application()
        app.router.add_post('/api/v1/swarm', handle)
        app.router.add_get('/api/v1/health', lambda r: web.json_response(self._health()))
        
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, self.host, self.port)
        await site.start()
        
        print(f"Swarm API server running on http://{self.host}:{self.port}")
        
        # Keep running
        while True:
            await asyncio.sleep(3600)


async def main():
    """Start the API server."""
    server = SwarmAPIServer(port=8080)
    await server.start()


if __name__ == "__main__":
    asyncio.run(main())
