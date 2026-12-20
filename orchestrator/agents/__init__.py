"""Agent implementations for the multi-agent research swarm."""
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from ..models import ModelRouter
from ..schemas import ScoutFinding, ScoutOutput
from ..tools import arxiv_search, blog_rss, github_search, producthunt_search


@dataclass
class AgentResult:
    success: bool
    data: Any = None
    error: str | None = None
    cost: float = 0.0
    tokens: int = 0
    run_id: str = ""


# Hand-written. Pydantic model_json_schema() emits $defs that the Messages API rejects.
SCOUT_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["findings"],
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["title", "url", "source", "relevance_score", "notes"],
                "properties": {
                    "title": {"type": "string"},
                    "url": {"type": "string"},
                    "source": {"type": "string"},
                    "relevance_score": {"type": "number"},
                    "notes": {"type": "string"},
                },
            },
        }
    },
}

EVALUATOR_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "actionability",
        "differentiation",
        "credibility",
        "engagement_potential",
        "commercial_impact",
        "decision",
    ],
    "properties": {
        "actionability": {"type": "number"},
        "differentiation": {"type": "number"},
        "credibility": {"type": "number"},
        "engagement_potential": {"type": "number"},
        "commercial_impact": {"type": "number"},
        "decision": {"type": "string", "enum": ["APPROVED", "RETURN", "REJECT"]},
    },
}

_ROLE_RESPONSE_SCHEMAS = {
    "scout": SCOUT_RESPONSE_SCHEMA,
    "evaluator": EVALUATOR_RESPONSE_SCHEMA,
}


class BaseAgent(ABC):
    """Base class for all swarm agents."""

    def __init__(self, model_router: ModelRouter, name: str, role: str):
        self.model_router = model_router
        self.name = name
        self.role = role
        self.cost = 0.0
        self.cost_unknown = False
        self.tokens = 0

    @abstractmethod
    async def run(self, *args, **kwargs) -> dict[str, Any]:
        """Execute the agent's task."""
        pass

    async def call_model(
        self,
        prompt: str,
        system_instruction: str,
        model_tier: str = "mid",
        max_tokens: int = 4096,
    ) -> str:
        """Call the configured LLM and return text response.

        Scout and evaluator roles attach a JSON schema. The router sends it
        only when that tier's provider is Anthropic. Fence-stripping remains
        the fallback when the model still wraps JSON in markdown.
        """
        response_schema = _ROLE_RESPONSE_SCHEMAS.get(self.role)
        result = await self.model_router.call(
            model_tier=model_tier,
            system=system_instruction,
            user=prompt,
            max_tokens=max_tokens,
            response_schema=response_schema,
        )
        cost = result.get("cost", 0)
        if isinstance(cost, str):
            self.cost_unknown = True
        elif isinstance(cost, (int, float)) and not isinstance(cost, bool):
            self.cost += float(cost)
        tokens = result.get("tokens", 0)
        if isinstance(tokens, int) and not isinstance(tokens, bool):
            self.tokens += tokens
        text = result.get("text", "")
        if response_schema is not None:
            text = _strip_code_fences(text)
        return text

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent": self.name,
            "role": self.role,
            "cost": "unknown" if self.cost_unknown else round(self.cost, 6),
            "tokens": self.tokens,
        }


# ─── SCOUTS ────────────────────────────────────────────────────────────────


def _strip_code_fences(text: str) -> str:
    """Remove surrounding markdown code fences so JSON in LLM output is parseable."""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].lstrip().startswith("```"):
            lines = lines[1:]
        while lines and lines[-1].lstrip().startswith("```"):
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    return stripped


def _json_candidates(text: str) -> list[str]:
    """Pull candidate JSON payloads out of LLM text (skips surrounding prose).

    Returns the outermost {...} slice and the outermost [...] slice, in that
    order; falls back to the stripped text when neither is present.
    """
    stripped = _strip_code_fences(text)
    candidates = []
    start, end = stripped.find("{"), stripped.rfind("}")
    if start != -1 and end > start:
        candidates.append(stripped[start : end + 1])
    start, end = stripped.find("["), stripped.rfind("]")
    if start != -1 and end > start:
        candidates.append(stripped[start : end + 1])
    return candidates or [stripped]


def _parse_scout_json(text: str) -> list[ScoutFinding]:
    """Parse a list of ScoutFinding from LLM text; raises ValueError on failure.

    Accepts {"findings": [...]} objects and bare [...] lists.
    model_validate_json is tried first; validation failures fall back to
    manual parsing of the raw JSON.
    """
    for candidate in _json_candidates(text):
        try:
            validated = ScoutOutput.model_validate_json(candidate)
        except ValidationError:
            continue
        if "findings" in json.loads(candidate):
            return validated.findings
    for candidate in _json_candidates(text):
        try:
            raw = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(raw, list):
            return [ScoutFinding.model_validate(item) for item in raw]
    raise ValueError("no valid ScoutOutput JSON found in model text")


async def _run_scout(
    agent: BaseAgent,
    research_prompt: str,
    system: str,
    tool_call,
) -> dict[str, Any]:
    """Shared scout flow: real tool call first, LLM fallback, pydantic-validated output.

    - Tool errors / empty results fall back to the LLM prompt path.
    - LLM output is validated against ScoutOutput (bare lists accepted);
      on validation failure the raw text is kept as findings.
    """
    try:
        raw_items = await tool_call(research_prompt, 5)
        tool_findings = [ScoutFinding.model_validate(item) for item in raw_items]
    except Exception:
        tool_findings = []

    if tool_findings:
        return {
            **agent.to_dict(),
            "findings": [f.model_dump() for f in tool_findings],
            "source": "tool",
        }

    text = await agent.call_model(research_prompt, system, "cheap")
    try:
        findings = _parse_scout_json(text)
        return {
            **agent.to_dict(),
            "findings": [f.model_dump() for f in findings],
            "source": "llm",
        }
    except (ValidationError, ValueError):
        return {**agent.to_dict(), "findings": text, "source": "llm_raw"}


class GitHubScout(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "GitHub Scout", "scout")

    async def run(self, research_prompt: str) -> dict[str, Any]:
        system = """You are a GitHub Trend Scout specializing in AI agent and multi-agent systems.
Find the most relevant GitHub repositories for the given research prompt.
Output ONLY valid JSON (no markdown), an object of the form:
{"findings": [{"title": "owner/repo", "url": "https://github.com/...",
"relevance_score": 0.0-1.0, "notes": "one-line description"}]}"""
        return await _run_scout(self, research_prompt, system, github_search)


class arXivScout(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "arXiv Scout", "scout")

    async def run(self, research_prompt: str) -> dict[str, Any]:
        system = """You are an arXiv Research Scout. Find recent papers relevant to the research prompt.
Output ONLY valid JSON (no markdown), an object of the form:
{"findings": [{"title": "...", "url": "https://arxiv.org/abs/...",
"relevance_score": 0.0-1.0, "notes": "one-line summary"}]}"""
        return await _run_scout(self, research_prompt, system, arxiv_search)


class ProductHuntScout(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Product Hunt Scout", "scout")

    async def run(self, research_prompt: str) -> dict[str, Any]:
        system = """You are a Product Hunt Scout. Find recently launched AI products relevant to the research prompt.
Output ONLY valid JSON (no markdown), an object of the form:
{"findings": [{"title": "product name", "url": "...",
"relevance_score": 0.0-1.0, "notes": "tagline + description"}]}"""
        return await _run_scout(self, research_prompt, system, producthunt_search)


class BlogScout(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Blog Scout", "scout")

    async def run(self, research_prompt: str) -> dict[str, Any]:
        system = """You are a Company Blog Scout. Find authoritative blog posts from AI companies relevant to the research prompt.
Output ONLY valid JSON (no markdown), an object of the form:
{"findings": [{"title": "...", "url": "...",
"relevance_score": 0.0-1.0, "notes": "company + key takeaways"}]}"""
        return await _run_scout(self, research_prompt, system, blog_rss)


# ─── ANALYSTS ───────────────────────────────────────────────────────────────


class PatternAnalyst(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Pattern Analyst", "analyst")

    async def run(self, scout_outputs: list, research_prompt: str) -> dict[str, Any]:
        system = """You are a Pattern Analyst. Analyze scout outputs and identify recurring patterns.
Output: confirmed_patterns, emerging_patterns, gaps, pattern_strength (1-5 for each)."""
        prompt = f"Research prompt: {research_prompt}\n\nScout outputs:\n{json.dumps(scout_outputs, default=str)}"
        text = await self.call_model(prompt, system, "mid")
        return {**self.to_dict(), "findings": text}


class GapAnalyst(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Gap Analyst", "analyst")

    async def run(self, scout_outputs: list, research_prompt: str) -> dict[str, Any]:
        system = """You are a Gap Analyst. Identify the biggest white spaces in the landscape.
Output: gaps with description, evidence, opportunity_size, difficulty, our_advantage."""
        prompt = f"Research prompt: {research_prompt}\n\nScout outputs:\n{json.dumps(scout_outputs, default=str)}"
        text = await self.call_model(prompt, system, "mid")
        return {**self.to_dict(), "findings": text}


# ─── CRITICS ────────────────────────────────────────────────────────────────


class QualityCritic(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Quality Critic", "critic")

    async def run(self, scout_outputs: list, analyst_outputs: list, research_prompt: str) -> dict[str, Any]:
        system = """You are a Quality Critic. Ruthlessly evaluate existing solutions for production quality.
Output: quality_score (1-5), quality_issues, what_is_missing for each solution."""
        prompt = f"Prompt: {research_prompt}\nScouts: {json.dumps(scout_outputs, default=str)}\nAnalysts: {json.dumps(analyst_outputs, default=str)}"
        text = await self.call_model(prompt, system, "mid")
        return {**self.to_dict(), "findings": text}


class CommercialCritic(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Commercial Critic", "critic")

    async def run(self, scout_outputs: list, analyst_outputs: list, research_prompt: str) -> dict[str, Any]:
        system = """You are a Commercial Critic. Evaluate whether findings translate to real revenue impact.
Output: commercial_viability_score (1-5), commercial_application, revenue_connection, verdict."""
        prompt = f"Prompt: {research_prompt}\nScouts: {json.dumps(scout_outputs, default=str)}\nAnalysts: {json.dumps(analyst_outputs, default=str)}"
        text = await self.call_model(prompt, system, "mid")
        return {**self.to_dict(), "findings": text}


# ─── SYNTHESIZER ────────────────────────────────────────────────────────────


class Synthesizer(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Synthesizer", "synthesizer")

    async def run(self, scout_outputs: list, analyst_outputs: list, critic_outputs: list, research_prompt: str) -> dict[str, Any]:
        system = """You are the Synthesizer. Take all scout, analyst, and critic outputs and design superior versions.
Output: solution_name, problem, existing_alternatives, our_solution, differentiation, implementation_notes, success_metrics."""
        prompt = f"Prompt: {research_prompt}\nScouts: {json.dumps(scout_outputs, default=str)}\nAnalysts: {json.dumps(analyst_outputs, default=str)}\nCritics: {json.dumps(critic_outputs, default=str)}"
        text = await self.call_model(prompt, system, "strong", max_tokens=8192)
        return {**self.to_dict(), "findings": text}


# ─── GTM TRANSLATOR ─────────────────────────────────────────────────────────


class GTMTranslator(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "GTM Translator", "translator")

    async def run(self, synth_result: dict, research_prompt: str) -> dict[str, Any]:
        system = """You are the GTM Translator. Convert technical solutions into go-to-market assets.
Output: sales_playbook, meddicc_integration, objection_handling, icp_definition, value_proposition, roi_framework, competitive_positioning, content_angles."""
        prompt = f"Prompt: {research_prompt}\nSynthesis: {json.dumps(synth_result, default=str)}"
        text = await self.call_model(prompt, system, "strong", max_tokens=8192)
        return {**self.to_dict(), "findings": text}


# ─── EVALUATOR ──────────────────────────────────────────────────────────────


class Evaluator(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Evaluator", "evaluator")

    async def run(self, gtm_result: dict, research_prompt: str) -> dict[str, Any]:
        system = """You are the Evaluator. Score each output before publishing.
Score (1-5): actionability, differentiation, credibility, engagement_potential, commercial_impact.
Decision: APPROVED (>=4.0) / RETURN (3.0-3.9) / REJECT (<3.0)."""
        prompt = f"Prompt: {research_prompt}\nGTM Translation: {json.dumps(gtm_result, default=str)}"
        text = await self.call_model(prompt, system, "mid")
        return {**self.to_dict(), "findings": text}
