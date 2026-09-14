"""Agent implementations for the multi-agent research swarm."""
import asyncio
import json
import os
import time
from abc import ABC, abstractmethod
from typing import Any

from .config import get_api_key
from .models import ModelRouter


class BaseAgent(ABC):
    """Base class for all swarm agents."""

    def __init__(self, model_router: ModelRouter, name: str, role: str):
        self.model_router = model_router
        self.name = name
        self.role = role
        self.cost = 0.0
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
        """Call the configured LLM and return text response."""
        result = await self.model_router.call(
            model_tier=model_tier,
            system=system_instruction,
            user=prompt,
            max_tokens=max_tokens,
        )
        self.cost += result.get("cost", 0)
        self.tokens += result.get("tokens", 0)
        return result.get("text", "")

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent": self.name,
            "role": self.role,
            "cost": round(self.cost, 6),
            "tokens": self.tokens,
        }


# ─── SCOUTS ────────────────────────────────────────────────────────────────


class GitHubScout(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "GitHub Scout", "scout")

    async def run(self, research_prompt: str) -> dict[str, Any]:
        system = """You are a GitHub Trend Scout specializing in AI agent and multi-agent systems.
Find the most relevant GitHub repositories for the given research prompt.
Output structured JSON with: name, url, stars, description, language, last_updated, relevance_score."""
        text = await self.call_model(research_prompt, system, "cheap")
        return {**self.to_dict(), "findings": text}


class arXivScout(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "arXiv Scout", "scout")

    async def run(self, research_prompt: str) -> dict[str, Any]:
        system = """You are an arXiv Research Scout. Find recent papers relevant to the research prompt.
Output structured JSON with: title, authors, arxiv_id, abstract, relevance_score, key_findings."""
        text = await self.call_model(research_prompt, system, "cheap")
        return {**self.to_dict(), "findings": text}


class ProductHuntScout(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Product Hunt Scout", "scout")

    async def run(self, research_prompt: str) -> dict[str, Any]:
        system = """You are a Product Hunt Scout. Find recently launched AI products relevant to the research prompt.
Output structured JSON with: name, tagline, upvotes, launch_date, url, description, relevance_score."""
        text = await self.call_model(research_prompt, system, "cheap")
        return {**self.to_dict(), "findings": text}


class BlogScout(BaseAgent):
    def __init__(self, model_router: ModelRouter):
        super().__init__(model_router, "Blog Scout", "scout")

    async def run(self, research_prompt: str) -> dict[str, Any]:
        system = """You are a Company Blog Scout. Find authoritative blog posts from AI companies relevant to the research prompt.
Output structured JSON with: title, company, url, date, key_takeaways, relevance_score."""
        text = await self.call_model(research_prompt, system, "cheap")
        return {**self.to_dict(), "findings": text}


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
