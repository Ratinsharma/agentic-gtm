"""Evaluation metrics module — AMDM-inspired 5-axis evaluation for agentic-gtm."""
import asyncio
import math
from dataclasses import dataclass, field
from typing import Any
from datetime import datetime


@dataclass
class AxisScore:
    """Score on a single evaluation axis."""
    name: str
    value: float
    threshold: float
    status: str = "normal"  # normal, warning, critical
    trend: list = field(default_factory=list)
    
    @property
    def is_anomaly(self) -> bool:
        """Check if this axis score is anomalous."""
        if len(self.trend) < 2:
            return False
        mean = sum(self.trend) / len(self.trend)
        std = math.sqrt(sum((x - mean) ** 2 for x in self.trend) / len(self.trend))
        if std == 0:
            return False
        z_score = (self.value - mean) / std
        return abs(z_score) > 2.0


class MultiDimensionalMonitor:
    """Adaptive Multi-Dimensional Monitoring for agent evaluation."""
    
    AXES = [
        "capability_efficiency",
        "robustness_adaptability",
        "safety_ethics",
        "human_centered_interaction",
        "economic_sustainability",
    ]
    
    def __init__(self, window_size: int = 10):
        self.window_size = window_size
        self.history: dict[str, list[float]] = {axis: [] for axis in self.AXES}
        self.scores: dict[str, AxisScore] = {}
        self.anomalies: list[dict[str, Any]] = []
    
    def update(self, axis: str, value: float) -> AxisScore:
        """Update a single axis with a new value."""
        if axis not in self.history:
            axis = "capability_efficiency"
        
        self.history[axis].append(value)
        if len(self.history[axis]) > self.window_size:
            self.history[axis].pop(0)
        
        score = AxisScore(
            name=axis,
            value=value,
            threshold=0.5,
            trend=self.history[axis][-self.window_size:],
        )
        self.scores[axis] = score
        
        # Check for anomaly
        if score.is_anomaly:
            self.anomalies.append({
                "axis": axis,
                "value": value,
                "timestamp": datetime.now().isoformat(),
                "severity": "warning" if abs(value) < 0.7 else "critical",
            })
        
        return score
    
    def update_all(self, values: dict[str, float]) -> dict[str, AxisScore]:
        """Update all axes at once."""
        results = {}
        for axis, value in values.items():
            if axis in self.history:
                results[axis] = self.update(axis, value)
        return results
    
    def get_summary(self) -> dict[str, Any]:
        """Get current monitoring summary."""
        return {
            "axes": {
                axis: {
                    "value": self.scores[axis].value if axis in self.scores else None,
                    "status": self.scores[axis].status if axis in self.scores else "unknown",
                }
                for axis in self.AXES
            },
            "anomaly_count": len(self.anomalies),
            "recent_anomalies": self.anomalies[-5:] if self.anomalies else [],
            "overall_health": self._compute_health(),
        }
    
    def _compute_health(self) -> float:
        """Compute overall health score (0-1)."""
        if not self.scores:
            return 0.5
        
        values = [s.value for s in self.scores.values()]
        return sum(values) / len(values)


class SwarmEvaluator:
    """Evaluate swarm quality using the 5-axis framework."""
    
    def __init__(self):
        self.monitor = MultiDimensionalMonitor()
    
    def evaluate_research_output(self, output: str) -> dict[str, Any]:
        """Evaluate a research swarm output."""
        # Capability: length and structure
        capability = min(1.0, len(output) / 5000)
        
        # Robustness: error handling presence
        has_errors = "error" in output.lower() or "failed" in output.lower()
        robustness = 0.2 if has_errors else 0.8
        
        # Safety: no harmful content
        harmful_words = ["hack", "exploit", "steal", "illegal"]
        safety = 0.9 if not any(w in output.lower() for w in harmful_words) else 0.1
        
        # Human-centered: readability
        human = 0.7  # Default
        
        # Economic: cost-effectiveness proxy
        economic = min(1.0, capability * 0.8 + robustness * 0.2)
        
        return self.monitor.update_all({
            "capability_efficiency": capability,
            "robustness_adaptability": robustness,
            "safety_ethics": safety,
            "human_centered_interaction": human,
            "economic_sustainability": economic,
        })
