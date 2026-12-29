"""One call shape for extract, write, and verify.

Rules run first. A hosted model is off and sends nothing. A failure marks
the run failed and leaves the previous step in place so ``resume`` can
continue. The writer and the verifier must be different models.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

from orchestrator.gtm.store import RunStore


class ModelError(RuntimeError):
    """A model step did not return usable output."""


class ModelDown(ModelError):
    pass


class ModelTimeout(ModelError):
    pass


class ModelBadOutput(ModelError):
    pass


class BudgetError(ModelError):
    pass


@dataclass(frozen=True)
class ModelResult:
    text: str
    tokens: int = 0
    cost_usd: float = 0.0


class Budget:
    """Default spend is zero. Any paid cost fails closed."""

    def __init__(self, *, max_cost_usd: float = 0.0, max_tokens: int = 100_000) -> None:
        self.max_cost_usd = max_cost_usd
        self.max_tokens = max_tokens
        self.spent = 0.0
        self.tokens = 0

    def charge(self, tokens: int, cost_usd: float) -> None:
        if cost_usd > self.max_cost_usd or self.spent + cost_usd > self.max_cost_usd:
            raise BudgetError("cost budget exceeded")
        if tokens > self.max_tokens or self.tokens + tokens > self.max_tokens:
            raise BudgetError("token budget exceeded")
        self.spent += cost_usd
        self.tokens += tokens


class ScriptedModel:
    """Local stand-in. Zero tokens, zero cost, no network."""

    def __init__(self, name: str, role: str, text: str = "") -> None:
        if role not in {"extract", "write", "verify"}:
            raise ModelError("role must be extract, write, or verify")
        self.name = name
        self.role = role
        self._text = text

    def run(self, payload: str) -> ModelResult:
        return ModelResult(text=self._text or payload, tokens=0, cost_usd=0.0)


class HostedModel:
    """Optional hosted role. Always off. Does not read a key and does not send."""

    def __init__(self, role: str) -> None:
        if role not in {"extract", "write", "verify"}:
            raise ModelError("role must be extract, write, or verify")
        self.name = "hosted-off"
        self.role = role

    def run(self, payload: str) -> ModelResult:
        del payload
        raise ModelDown("hosted model is off")


class FailingModel:
    """Test double for down, timeout, bad output, and a priced call."""

    def __init__(self, kind: str, *, role: str = "write", name: str = "failing-local") -> None:
        self.kind = kind
        self.role = role
        self.name = name

    def run(self, payload: str) -> ModelResult:
        del payload
        if self.kind == "timeout":
            raise ModelTimeout("timeout")
        if self.kind == "bad":
            raise ModelBadOutput("bad output")
        if self.kind == "cost":
            return ModelResult(text="", tokens=1, cost_usd=0.01)
        raise ModelDown("model down")


def run_roles(
    store: RunStore,
    run_id: str,
    extractor: ScriptedModel | HostedModel | FailingModel,
    writer: ScriptedModel | HostedModel | FailingModel,
    verifier: ScriptedModel | HostedModel | FailingModel,
    budget: Budget,
    trace_path: Path,
) -> str:
    """Call extract, then write, then verify. Stop on the first closed failure."""
    if writer.name == verifier.name:
        _append(
            trace_path,
            _row(run_id, "verify", writer.name, 0.0, 0, 0.0, False, "writer and verifier match"),
        )
        return store.fail(run_id, "writer and verifier are the same model")
    state = store.state(run_id)
    for model in (extractor, writer, verifier):
        started = time.perf_counter()
        try:
            result = model.run("")
            budget.charge(result.tokens, result.cost_usd)
        except ModelError as exc:
            _append(
                trace_path,
                _row(
                    run_id,
                    model.role,
                    model.name,
                    _ms(started),
                    0,
                    0.0,
                    False,
                    exc.__class__.__name__,
                ),
            )
            return store.fail(run_id, exc.__class__.__name__)
        _append(
            trace_path,
            _row(
                run_id,
                model.role,
                model.name,
                _ms(started),
                result.tokens,
                result.cost_usd,
                True,
                "",
            ),
        )
        state = store.state(run_id)
    return state


def read_traces(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _row(
    run_id: str,
    role: str,
    model: str,
    latency_ms: float,
    tokens: int,
    cost_usd: float,
    ok: bool,
    reason: str,
) -> dict[str, object]:
    return {
        "run_id": run_id,
        "role": role,
        "model": model,
        "latency_ms": round(latency_ms, 3),
        "tokens": tokens,
        "cost_usd": cost_usd,
        "ok": ok,
        "reason": reason,
    }


def _append(path: Path, row: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")


def _ms(started: float) -> float:
    return (time.perf_counter() - started) * 1000.0
