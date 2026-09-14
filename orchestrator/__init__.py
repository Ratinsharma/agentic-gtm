"""Orchestrator package for multi-agent research swarm."""
from .agents import (
    GitHubScout,
    arXivScout,
    ProductHuntScout,
    BlogScout,
    PatternAnalyst,
    GapAnalyst,
    QualityCritic,
    CommercialCritic,
    Synthesizer,
    GTMTranslator,
    Evaluator,
)
from .models import ModelRouter
from .config import load_config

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
    "load_config",
]
