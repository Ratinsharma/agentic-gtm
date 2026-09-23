"""Pydantic schemas for agent outputs in the research swarm.

Scouts return validated ScoutOutput objects; downstream agents may adopt
Analysis / CriticScore / Synthesis as their output contracts evolve.
"""
from pydantic import BaseModel, Field


class ScoutFinding(BaseModel):
    """A single finding returned by a scout (tool result or LLM extraction)."""

    title: str
    url: str = ""
    source: str = ""
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)
    notes: str = ""


class ScoutOutput(BaseModel):
    """Validated output of a scout agent."""

    findings: list[ScoutFinding] = Field(default_factory=list)


class Analysis(BaseModel):
    """Validated analyst output: recurring patterns and gaps in the landscape."""

    confirmed_patterns: list[str] = Field(default_factory=list)
    emerging_patterns: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)


class CriticScore(BaseModel):
    """A critic's 0-5 evaluation of a solution (quality or commercial viability)."""

    score: float = Field(default=0.0, ge=0.0, le=5.0)
    issues: list[str] = Field(default_factory=list)
    verdict: str = ""


class Synthesis(BaseModel):
    """Validated synthesizer output describing the designed solution."""

    solution_name: str = ""
    problem: str = ""
    our_solution: str = ""
    differentiation: str = ""
    success_metrics: list[str] = Field(default_factory=list)
