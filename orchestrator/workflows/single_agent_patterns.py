"""Single agent patterns — quick win workflows."""
import asyncio
from orchestrator.models import ModelRouter
from orchestrator.config import load_config


async def research_summarize(query: str) -> dict:
    """Research a topic and summarize."""
    router = ModelRouter(load_config())
    system = "You are a research analyst. Provide a structured summary."
    result = await router.call('mid', system, f"Research: {query}", max_tokens=2048)
    await router.close()
    return {"query": query, "summary": result["text"]}


async def meddicc_qualification(company: str, notes: str) -> dict:
    """Run MEDDPICC qualification on a deal."""
    router = ModelRouter(load_config())
    system = """You are a MEDDPICC qualification expert. Score each dimension 1-5:
Metrics, Economic Buyer, Decision Criteria, Decision Process, Paper Process, Implicate the Pain, Competition."""
    result = await router.call('mid', system, f"Company: {company}\nNotes: {notes}", max_tokens=4096)
    await router.close()
    return {"company": company, "meddpicc": result["text"]}
