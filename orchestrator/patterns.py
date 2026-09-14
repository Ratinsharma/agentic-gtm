"""Pattern selector for multi-agent orchestration."""
from enum import Enum
from typing import Any


class OrchestrationPattern(Enum):
    """Six production orchestration patterns."""
    SEQUENTIAL_PIPELINE = "sequential_pipeline"
    PARALLEL_FAN_OUT = "parallel_fan_out"
    MULTI_AGENT_DEBATE = "multi_agent_debate"
    SWARM = "swarm"
    BLACKBOARD = "blackboard"
    HYBRID = "hybrid"


class PatternSelector:
    """Select the right orchestration pattern for a task."""
    
    PATTERNS = {
        OrchestrationPattern.SEQUENTIAL_PIPELINE: {
            "description": "Strict A→B→C linear flow",
            "latency": "Sum of steps",
            "best_for": ["Content creation", "Compliance review", "Data validation"],
            "agents_needed": "2-5",
        },
        OrchestrationPattern.PARALLEL_FAN_OUT: {
            "description": "Concurrent workers, synthesizer merge",
            "latency": "Max of branches",
            "best_for": ["Research", "Multi-source analysis", "Fast aggregation"],
            "agents_needed": "3-8",
        },
        OrchestrationPattern.MULTI_AGENT_DEBATE: {
            "description": "Adversarial review, truth through critique",
            "latency": "Rounds × agent count",
            "best_for": ["Quality assurance", "Hallucination reduction", "Final review"],
            "agents_needed": "2-4",
        },
        OrchestrationPattern.SWARM: {
            "description": "Peer-to-peer, termination rules",
            "latency": "Unpredictable",
            "best_for": ["Code review debate", "Emergent optimization"],
            "agents_needed": "3-6",
        },
        OrchestrationPattern.BLACKBOARD: {
            "description": "Shared workspace, precondition triggers",
            "latency": "Async",
            "best_for": ["Hours-to-days workflows", "Heterogeneous tasks"],
            "agents_needed": "4-10",
        },
        OrchestrationPattern.HYBRID: {
            "description": "Router + supervisor + pipeline + parallel",
            "latency": "Mixed",
            "best_for": ["Enterprise content platforms", "Complex GTM workflows"],
            "agents_needed": "5-12",
        },
    }
    
    @classmethod
    def select(cls, task_type: str, urgency: str = "normal") -> dict[str, Any]:
        """Select best pattern for a task type."""
        task_lower = task_type.lower()
        
        if "research" in task_lower or "analysis" in task_lower:
            return {"pattern": OrchestrationPattern.PARALLEL_FAN_OUT, **cls.PATTERNS[OrchestrationPattern.PARALLEL_FAN_OUT]}
        elif "content" in task_lower or "write" in task_lower:
            return {"pattern": OrchestrationPattern.SEQUENTIAL_PIPELINE, **cls.PATTERNS[OrchestrationPattern.SEQUENTIAL_PIPELINE]}
        elif "review" in task_lower or "quality" in task_lower:
            return {"pattern": OrchestrationPattern.MULTI_AGENT_DEBATE, **cls.PATTERNS[OrchestrationPattern.MULTI_AGENT_DEBATE]}
        elif "enterprise" in task_lower or "complex" in task_lower:
            return {"pattern": OrchestrationPattern.HYBRID, **cls.PATTERNS[OrchestrationPattern.HYBRID]}
        else:
            return {"pattern": OrchestrationPattern.SEQUENTIAL_PIPELINE, **cls.PATTERNS[OrchestrationPattern.SEQUENTIAL_PIPELINE]}
