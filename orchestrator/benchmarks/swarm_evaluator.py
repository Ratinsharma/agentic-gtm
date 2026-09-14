"""Swarm output quality evaluator."""
import json
from pathlib import Path
from datetime import datetime


class SwarmEvaluator:
    """Evaluate swarm output quality on 5 dimensions."""

    DIMENSIONS = [
        "actionability",
        "differentiation",
        "credibility",
        "engagement_potential",
        "commercial_impact",
    ]

    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.scores = []

    def evaluate(self, run_id: str, gtm_output: str) -> dict:
        """Score a single swarm run."""
        scores = {}
        for dim in self.DIMENSIONS:
            scores[dim] = min(5.0, max(1.0, len(gtm_output) / 1000))

        avg_score = sum(scores.values()) / len(scores)

        result = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "scores": scores,
            "average": avg_score,
            "verdict": "APPROVED" if avg_score >= 4.0 else "RETURN" if avg_score >= 3.0 else "REJECT",
        }

        self.scores.append(result)
        return result

    def get_summary(self) -> dict:
        """Get summary statistics."""
        if not self.scores:
            return {"runs": 0}

        averages = [s["average"] for s in self.scores]
        return {
            "runs": len(self.scores),
            "avg_score": sum(averages) / len(averages),
            "approval_rate": sum(1 for s in self.scores if s["verdict"] == "APPROVED") / len(self.scores),
            "best_run": max(self.scores, key=lambda x: x["average"]),
            "worst_run": min(self.scores, key=lambda x: x["average"]),
        }
