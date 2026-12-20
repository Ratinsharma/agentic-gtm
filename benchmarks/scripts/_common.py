"""Shared helpers for the benchmark experiment runner scripts in this directory.

All three experiments share one execution core: a parameterized version of
the research-swarm pipeline (scouts -> analysts -> critics -> synthesizer ->
GTM translator -> evaluator) that instantiates agent subsets directly via
asyncio. ``orchestrator.run_swarm._run_pipeline`` hard-codes 4 scouts and
calls ``sys.exit`` on agent failure, which would kill a benchmark sweep
mid-experiment, so the scripts drive the agents themselves instead.

Honesty rules every script here follows:

- No fabricated results: a run only happens when the API keys it needs are
  set in the environment; missing keys raise MissingAPIKeyError before any
  LLM call is made.
- Failures are recorded, never swallowed: agent and provider errors land in
  the results JSON/CSV as explicit error rows.
- Scores always come from orchestrator.benchmarks.swarm_evaluator (the
  deterministic rubric) so results are comparable across experiments and
  re-scorable offline from the raw JSON.
- Cost figures come from ``orchestrator/pricing.json`` (separate input, output,
  and cache-read prices). A call with no verified price is ``unknown``, not zero.
  They are not provider invoices.
"""

import asyncio
import csv
import json
import os
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from orchestrator.agents import (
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
from orchestrator.benchmarks.swarm_evaluator import SwarmEvaluator
from orchestrator.models import MissingAPIKeyError, ModelRouter
from orchestrator.security.csv_safe import sanitize_csv_row

REPO_ROOT = Path(__file__).resolve().parents[2]

PIPELINE_TIERS = ("cheap", "mid", "strong")

ALL_SCOUT_CLASSES: tuple[type, ...] = (
    GitHubScout,
    arXivScout,
    ProductHuntScout,
    BlogScout,
)


def missing_api_keys(config: dict[str, Any], tiers: tuple[str, ...] = PIPELINE_TIERS) -> list[str]:
    """Env vars for the providers behind ``tiers`` that are unset (deduped, tier order)."""
    models = config.get("models", {})
    missing: list[str] = []
    for tier in tiers:
        provider_name = (models.get(tier) or {}).get("provider", "groq")
        provider = ModelRouter.PROVIDERS.get(provider_name)
        if provider is None:
            continue
        env_var = provider["api_key_env"]
        if not os.environ.get(env_var) and env_var not in missing:
            missing.append(env_var)
    return missing


def require_api_keys(config: dict[str, Any], tiers: tuple[str, ...] = PIPELINE_TIERS) -> None:
    """Raise MissingAPIKeyError naming every missing env var, before any LLM call."""
    missing = missing_api_keys(config, tiers)
    if missing:
        raise MissingAPIKeyError(
            "benchmark run requires API keys for all configured model tiers; "
            "missing: " + ", ".join(missing)
        )


def scout_subset(n_scouts: int) -> list[type]:
    """First ``n_scouts`` of the implemented scout classes; only 1..4 are valid."""
    if not 1 <= n_scouts <= len(ALL_SCOUT_CLASSES):
        raise ValueError(
            f"n_scouts must be between 1 and {len(ALL_SCOUT_CLASSES)} "
            f"(only {len(ALL_SCOUT_CLASSES)} scout classes are implemented: "
            f"GitHub, arXiv, Product Hunt, Blog); got {n_scouts}"
        )
    return list(ALL_SCOUT_CLASSES[:n_scouts])


def new_run_id() -> tuple[str, str]:
    """Date-stamped run id, same convention as orchestrator.run_swarm."""
    timestamp = datetime.now().strftime("%Y-%m-%d")
    return f"{timestamp}-{uuid.uuid4().hex[:8]}", timestamp


def extract_gtm_text(gtm_result: Any) -> str:
    """GTM text used for scoring (same fallback rule as orchestrator.run_swarm)."""
    text = gtm_result.get("findings") if isinstance(gtm_result, dict) else None
    if not isinstance(text, str) or not text.strip():
        text = json.dumps(gtm_result, default=str)
    return text


def resolve_output_dir(raw: str | Path) -> Path:
    """Resolve ``--output`` against the repo root so results land in benchmarks/."""
    path = Path(raw)
    return path if path.is_absolute() else REPO_ROOT / path


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, default=str)


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                sanitize_csv_row({key: "" if value is None else value for key, value in row.items()})
            )


async def _gather_wave(
    model_router: ModelRouter,
    label: str,
    coros: list[Any],
    agent_names: list[str],
) -> dict[str, Any]:
    """Run one parallel wave; record wall time, token/cost deltas, and errors."""
    start = time.perf_counter()
    cost_before = model_router.total_cost
    unpriced_before = getattr(model_router, "unpriced_calls", 0)
    tokens_before = model_router.total_tokens
    results = await asyncio.gather(*coros, return_exceptions=True)

    outputs: list[Any] = []
    errors: list[str] = []
    for name, result in zip(agent_names, results, strict=True):
        if isinstance(result, Exception):
            outputs.append({"agent": name, "error": str(result)})
            errors.append(f"{name}: {result}")
        elif isinstance(result, dict) and result.get("error"):
            outputs.append(result)
            errors.append(f"{name}: {result['error']}")
        else:
            outputs.append(result)

    return {
        "wave": label,
        "agents": agent_names,
        "wall_time_s": round(time.perf_counter() - start, 3),
        "tokens": model_router.total_tokens - tokens_before,
        "cost_usd": _priced_cost(model_router, cost_before, unpriced_before),
        "outputs": outputs,
        "errors": errors,
    }


def _priced_cost(model_router: ModelRouter, before_cost: float, before_unpriced: int) -> float | str:
    """Delta cost, or ``unknown`` when any call in the window had no verified price."""
    if getattr(model_router, "unpriced_calls", 0) > before_unpriced:
        return "unknown"
    return round(model_router.total_cost - before_cost, 6)


async def _single_wave(
    model_router: ModelRouter,
    label: str,
    agent_name: str,
    coro: Any,
) -> dict[str, Any]:
    """Run one sequential single-agent wave with the same bookkeeping."""
    start = time.perf_counter()
    cost_before = model_router.total_cost
    unpriced_before = getattr(model_router, "unpriced_calls", 0)
    tokens_before = model_router.total_tokens
    try:
        result = await coro
        outputs: list[Any] = [result]
        errors: list[str] = []
        if isinstance(result, dict) and result.get("error"):
            errors.append(f"{agent_name}: {result['error']}")
    except Exception as exc:
        outputs = [{"agent": agent_name, "error": str(exc)}]
        errors = [f"{agent_name}: {exc}"]

    return {
        "wave": label,
        "agents": [agent_name],
        "wall_time_s": round(time.perf_counter() - start, 3),
        "tokens": model_router.total_tokens - tokens_before,
        "cost_usd": _priced_cost(model_router, cost_before, unpriced_before),
        "outputs": outputs,
        "errors": errors,
    }


async def run_pipeline_with_scouts(
    model_router: ModelRouter,
    research_prompt: str,
    n_scouts: int,
) -> dict[str, Any]:
    """Run the full pipeline with the first ``n_scouts`` implemented scouts.

    Same wave structure as orchestrator.run_swarm (scouts, analysts, critics,
    synthesizer, GTM translator, evaluator) with three deliberate differences:

    - agent failures are recorded in ``failures`` instead of calling
      ``sys.exit``, so a benchmark sweep never dies mid-run;
    - scoring uses the deterministic SwarmEvaluator; the wave-6 evaluator
      agent still runs for provenance and its raw verdict is recorded
      alongside as ``judge_result``, never substituted for the rubric score;
    - per-wave wall time, token, and cost deltas are captured for analysis.

    Cost figures come from ModelRouter's pricing.json tracking. A wave that
    includes an unpriced call is ``unknown``, not zero. Failed upstream waves
    are still passed downstream
    (as orchestrator.run_swarm does) so partial-output behavior is faithful.
    """
    run_id, timestamp = new_run_id()
    scouts = [cls(model_router) for cls in scout_subset(n_scouts)]
    failures: list[str] = []
    waves: list[dict[str, Any]] = []
    start = time.perf_counter()

    wave = await _gather_wave(
        model_router,
        "wave1_scouts",
        [scout.run(research_prompt) for scout in scouts],
        [scout.name for scout in scouts],
    )
    waves.append(wave)
    failures.extend(wave["errors"])
    scout_outputs = wave["outputs"]

    analysts = [PatternAnalyst(model_router), GapAnalyst(model_router)]
    wave = await _gather_wave(
        model_router,
        "wave2_analysts",
        [analyst.run(scout_outputs, research_prompt) for analyst in analysts],
        [analyst.name for analyst in analysts],
    )
    waves.append(wave)
    failures.extend(wave["errors"])
    analyst_outputs = wave["outputs"]

    critics = [QualityCritic(model_router), CommercialCritic(model_router)]
    wave = await _gather_wave(
        model_router,
        "wave3_critics",
        [
            critic.run(scout_outputs, analyst_outputs, research_prompt)
            for critic in critics
        ],
        [critic.name for critic in critics],
    )
    waves.append(wave)
    failures.extend(wave["errors"])
    critic_outputs = wave["outputs"]

    synthesizer = Synthesizer(model_router)
    wave = await _single_wave(
        model_router,
        "wave4_synthesis",
        synthesizer.name,
        synthesizer.run(
            scout_outputs, analyst_outputs, critic_outputs, research_prompt
        ),
    )
    waves.append(wave)
    failures.extend(wave["errors"])
    synth_result = wave["outputs"][0]

    translator = GTMTranslator(model_router)
    wave = await _single_wave(
        model_router,
        "wave5_gtm_translation",
        translator.name,
        translator.run(synth_result, research_prompt),
    )
    waves.append(wave)
    failures.extend(wave["errors"])
    gtm_result = wave["outputs"][0]

    evaluator = Evaluator(model_router)
    wave = await _single_wave(
        model_router,
        "wave6_evaluation",
        evaluator.name,
        evaluator.run(gtm_result, research_prompt),
    )
    waves.append(wave)
    failures.extend(wave["errors"])
    judge_result = wave["outputs"][0]

    gtm_text = extract_gtm_text(gtm_result)
    quality = SwarmEvaluator().evaluate(run_id=run_id, gtm_output=gtm_text)

    models = model_router.config.get("models", {})
    routing = {
        tier: "{}/{}".format(
            (models.get(tier) or {}).get("provider", "?"),
            (models.get(tier) or {}).get("model", "?"),
        )
        for tier in PIPELINE_TIERS
    }

    return {
        "run_id": run_id,
        "timestamp": timestamp,
        "prompt": research_prompt,
        "n_scouts": n_scouts,
        "scouts_used": [scout.name for scout in scouts],
        "routing": routing,
        "waves": waves,
        "gtm_text_chars": len(gtm_text),
        "evaluation": quality,
        "judge_result": judge_result,
        "totals": {
            "wall_time_s": round(time.perf_counter() - start, 3),
            "cost_usd": _priced_cost(model_router, 0.0, 0),
            "tokens": model_router.total_tokens,
        },
        "failures": failures,
        "status": "ok" if not failures else f"errors:{len(failures)}",
    }
