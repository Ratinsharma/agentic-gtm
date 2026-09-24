"""Orchestrator package for multi-agent research swarm."""
from .agents import (
    BlogScout,
    CommercialCritic,
    Evaluator,
    GapAnalyst,
    GitHubScout,
    GTMTranslator,
    PatternAnalyst,
    ProductHuntScout,
    QualityCritic,
    Synthesizer,
    arXivScout,
)
from .config import load_config
from .models import ModelRouter
from .objection_copilot import ObjectionCopilot

__all__ = [
    "GitHubScout",
    "arXivScout",
    "ProductHuntScout",
    "BlogScout",
    "PatternAnalyst",
    "GapAnalyst",
    "QualityCritic",
    "CommercialCritic",
    "Synthesizer",
    "GTMTranslator",
    "Evaluator",
    "ModelRouter",
    "ObjectionCopilot",
    "load_config",
]
