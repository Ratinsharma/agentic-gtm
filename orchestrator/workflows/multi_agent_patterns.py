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


async def objection_handler(company: str, objection: str) -> dict:
    """Generate objection handling playbook."""
    router = ModelRouter(load_config())
    system = """You are an expert objection handler for AI sales.
Provide: reframing technique, evidence to use, exact wording, follow-up question."""
    result = await router.call('strong', system, f"Company: {company}\nObjection: {objection}", max_tokens=4096)
    await router.close()
    return {"company": company, "objection": objection, "response": result["text"]}
