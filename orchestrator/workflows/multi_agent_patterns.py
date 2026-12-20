"""Multi-agent patterns — parallel workflow execution."""
import asyncio

from orchestrator.config import load_config
from orchestrator.models import ModelRouter


async def parallel_research(queries: list) -> list:
    """Research multiple topics in parallel."""
    router = ModelRouter(load_config())
    tasks = []
    for q in queries:
        system = "Quick research analyst. Be concise."
        tasks.append(router.call('cheap', system, q, max_tokens=1024))
    results = await asyncio.gather(*tasks)
    await router.close()
    return [{"query": q, "result": r["text"]} for q, r in zip(queries, results, strict=True)]
