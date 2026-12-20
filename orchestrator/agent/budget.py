"""USD cap for model calls. Unknown prices refuse to spend against a cap."""

from __future__ import annotations

from typing import Any

from orchestrator.agent.errors import BudgetError
from orchestrator.models import compute_cost, load_pricing


class Budget:
    """Tracks one run. ``max_usd`` of None means no cap."""

    def __init__(self, max_usd: float | None, pricing: dict[str, Any] | None = None) -> None:
        if max_usd is not None and max_usd < 0:
            raise BudgetError("max-usd must be zero or positive")
        self.max_usd = max_usd
        self.pricing = load_pricing() if pricing is None else pricing
        self.input_tokens = 0
        self.output_tokens = 0
        self.cache_read_tokens = 0
        self.cost: float | str = 0
        self._refused_unknown = False

    def before_call(self, model_id: str) -> None:
        if self.max_usd is None:
            return
        probe = compute_cost(self.pricing, model_id, input_tokens=1, output_tokens=1)
        if probe == "unknown" or isinstance(self.cost, str):
            self.cost = "unknown"
            if self.input_tokens == 0 and self.output_tokens == 0:
                self._refused_unknown = True
            raise BudgetError("cost unknown; refusing to spend against a USD cap")
        if self.cost >= self.max_usd:
            raise BudgetError("budget cap reached")

    def add(
        self,
        model_id: str,
        *,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
    ) -> None:
        part = compute_cost(
            self.pricing,
            model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=cache_read_tokens,
        )
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.cache_read_tokens += cache_read_tokens
        if part == "unknown" or isinstance(self.cost, str):
            self.cost = "unknown"
        else:
            self.cost = float(self.cost) + float(part)
        if self.max_usd is not None and (isinstance(self.cost, str) or self.cost > self.max_usd):
            raise BudgetError("budget cap exceeded")

    def token_usage(self) -> dict[str, int | None]:
        if self._refused_unknown:
            return {
                "input_tokens": None,
                "output_tokens": None,
                "cache_read_tokens": None,
            }
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cache_read_tokens": self.cache_read_tokens,
        }
