"""Deliberately NOT used by the Copilot. Kept as the contrast case: this is what free generation looks like."""

from orchestrator.config import load_config
from orchestrator.models import ModelRouter


async def objection_handler(company: str, objection: str) -> dict:
    """Generate objection handling playbook."""
    router = ModelRouter(load_config())
    system = """You are an expert objection handler for AI sales.
Provide: reframing technique, evidence to use, exact wording, follow-up question."""
    result = await router.call(
        "strong",
        system,
        f"Company: {company}\nObjection: {objection}",
        max_tokens=4096,
    )
    await router.close()
    return {"company": company, "objection": objection, "response": result["text"]}
