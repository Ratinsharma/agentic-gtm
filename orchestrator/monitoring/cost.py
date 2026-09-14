"""Cost tracking dashboard for agentic-gtm."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class CostEntry:
    """Single cost entry."""
    provider: str
    model: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class CostTracker:
    """Track LLM costs across providers and models."""
    
    def __init__(self):
        self.entries: list[CostEntry] = []
        self.budget_limit: float = 100.0  # USD
    
    def add_entry(self, provider: str, model: str, tokens_in: int, tokens_out: int):
        """Add a cost entry."""
        cost = self._compute_cost(provider, model, tokens_in, tokens_out)
        entry = CostEntry(
            provider=provider,
            model=model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost,
        )
        self.entries.append(entry)
        return entry
    
    def _compute_cost(self, provider: str, model: str, tokens_in: int, tokens_out: int) -> float:
        """Compute cost based on provider/model rates."""
        rates = {
            "groq": 0.075,
            "gemini": 0.15,
            "anthropic": 3.0,
            "openrouter": 0.25,
        }
        rate = rates.get(provider, 0.15)
        total_tokens = tokens_in + tokens_out
        return (total_tokens / 1_000_000) * rate
    
    def get_summary(self) -> dict[str, Any]:
        """Get cost summary."""
        if not self.entries:
            return {"total_cost": 0, "entries": 0}
        
        total = sum(e.cost_usd for e in self.entries)
        by_provider = {}
        for e in self.entries:
            by_provider[e.provider] = by_provider.get(e.provider, 0) + e.cost_usd
        
        return {
            "total_cost": round(total, 6),
            "entries": len(self.entries),
            "by_provider": {k: round(v, 6) for k, v in by_provider.items()},
            "budget_remaining": round(self.budget_limit - total, 6),
            "budget_pct": round(total / self.budget_limit * 100, 2),
        }
