#!/usr/bin/env python3
"""Experiment 3: model routing strategy comparison.

Runs the same prompt through the full pipeline under different model routing
strategies, then reports latency / cost / quality per strategy via the
deterministic SwarmEvaluator (APPROVED / RETURN / REJECT):

    default     — repo default routing: anthropic claude-haiku-5-5 scouts,
                  gemini analysts/critics, anthropic claude-sonnet-5-5
                  synthesizer/translator
    all-cheap   — groq openai/gpt-oss-20b for every role (optional Groq
                  baseline; not DEFAULT_CONFIG's cheap tier)
    all-mid     — gemini-2.5-flash for every role (the mid default)
    all-strong  — claude-sonnet-5-5 for every role (the strong default)

``all-cheap`` is the verified Groq model id, not the cheap default. The cheap
default is ``claude-haiku-5-5``. ``all-mid`` still uses the mid default.

Honesty rules:
- A strategy only runs if every provider it uses has its key set; strategies
  whose keys are missing are recorded as SKIPPED rows naming the missing env
  var — never fabricated.
- If no provider key is set at all, the script fails with MissingAPIKeyError
  before any LLM call is made: no fake runs.
- Each completed run makes real, billable LLM API calls.

Results: benchmarks/model-routing/<run_id>-<strategy>.json (raw per-strategy
record) plus strategies.csv (one row per strategy, completed or skipped).
``strategies.csv`` always reflects the latest sweep; historical sweeps stay
preserved in the per-run JSON files.

Usage (from the repo root):
    python benchmarks/scripts/run_model_routing.py "your research prompt"
    python benchmarks/scripts/run_model_routing.py "your prompt" --strategies default,all-cheap
"""

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from benchmarks.scripts._common import (  # noqa: E402
    PIPELINE_TIERS,
    MissingAPIKeyError,
    ModelRouter,
    missing_api_keys,
    resolve_output_dir,
    run_pipeline_with_scouts,
    scout_subset,
    write_csv,
    write_json,
)
from orchestrator.config import load_config  # noqa: E402

PROVIDER_ENV_VARS = ("GROQ_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY")

_STRATEGY_MODELS: dict[str, dict[str, dict[str, str]]] = {
    "default": {},
    "all-cheap": {
        tier: {"provider": "groq", "model": "openai/gpt-oss-20b"} for tier in PIPELINE_TIERS
    },
    "all-mid": {
        tier: {"provider": "gemini", "model": "gemini-2.5-flash"} for tier in PIPELINE_TIERS
    },
    "all-strong": {
        tier: {"provider": "anthropic", "model": "claude-sonnet-5-5"}
        for tier in PIPELINE_TIERS
    },
}

STRATEGY_FIELDS = [
    "strategy",
    "run_id",
    "status",
    "routing",
    "wall_time_s",
    "cost_usd",
    "tokens",
    "average_score",
    "verdict",
    "missing_keys",
    "agent_failures",
]


def _strategy_config(base_config: dict, strategy: str) -> dict:
    overrides = _STRATEGY_MODELS[strategy]
    if not overrides:
        return dict(base_config)
    models = {**base_config.get("models", {}), **overrides}
    return {**base_config, "models": models}


def _routing_label(config: dict) -> str:
    models = config.get("models", {})
    return "; ".join(
        f"{tier}={(models.get(tier) or {}).get('provider', '?')}"
        f"/{(models.get(tier) or {}).get('model', '?')}"
        for tier in PIPELINE_TIERS
    )


async def _run(args: argparse.Namespace, config: dict, output_dir: Path) -> int:
    print(f"=== Experiment 3: model routing strategies — prompt: {args.prompt} ===")
    print("NOTE: completed strategies make real, billable LLM API calls.")
    rows: list[dict] = []
    completed = 0
    for strategy in args.strategies:
        strategy_config = _strategy_config(config, strategy)
        missing = missing_api_keys(strategy_config, PIPELINE_TIERS)
        if missing:
            missing_keys = ",".join(missing)
            print(f"\n--- {strategy}: SKIPPED (missing key: {missing_keys}) ---")
            rows.append(
                {
                    "strategy": strategy,
                    "run_id": "",
                    "status": "skipped",
                    "routing": _routing_label(strategy_config),
                    "wall_time_s": "",
                    "cost_usd": "",
                    "tokens": "",
                    "average_score": "",
                    "verdict": "",
                    "missing_keys": missing_keys,
                    "agent_failures": "",
                }
            )
            continue

        print(f"\n--- {strategy} ---")
        model_router = ModelRouter(strategy_config)
        try:
            result = await run_pipeline_with_scouts(model_router, args.prompt, args.scouts)
        finally:
            await model_router.close()

        write_json(output_dir / f"{result['run_id']}-{strategy}.json", result)
        totals = result["totals"]
        row = {
            "strategy": strategy,
            "run_id": result["run_id"],
            "status": result["status"],
            "routing": _routing_label(strategy_config),
            "wall_time_s": totals["wall_time_s"],
            "cost_usd": totals["cost_usd"],
            "tokens": totals["tokens"],
            "average_score": result["evaluation"]["average"],
            "verdict": result["evaluation"]["verdict"],
            "missing_keys": "",
            "agent_failures": "; ".join(result["failures"]),
        }
        rows.append(row)
        completed += 1
        print(
            f"  run_id={row['run_id']}  status={row['status']}  "
            f"wall={row['wall_time_s']}s  cost=${row['cost_usd']}  "
            f"tokens={row['tokens']}  score={row['average_score']}/5  "
            f"verdict={row['verdict']}"
        )
        if row["agent_failures"]:
            print(f"  agent failures: {row['agent_failures']}")

    csv_path = output_dir / "strategies.csv"
    write_csv(csv_path, STRATEGY_FIELDS, rows)
    print(f"\nResults written to: {csv_path}")
    print("Raw per-strategy JSON written alongside; historical sweeps are preserved.")

    failed = [row for row in rows if row["status"] not in ("ok", "skipped")]
    if failed or completed == 0:
        print(
            f"\n{len(failed)} strategy run(s) had agent errors; "
            f"{len(rows) - completed} skipped for missing keys. See the CSV.",
            file=sys.stderr,
        )
        return 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Experiment 3: model routing strategy comparison "
            "(real pipeline runs; requires API keys)"
        )
    )
    parser.add_argument("prompt", help="Research prompt given to every strategy")
    parser.add_argument(
        "--strategies",
        default="default,all-cheap,all-mid,all-strong",
        help=(
            "Comma-separated strategies to run "
            f"(choose from: {', '.join(_STRATEGY_MODELS)}; default: all four)"
        ),
    )
    parser.add_argument(
        "--scouts",
        type=int,
        default=4,
        help="Scout count, 1-4 (default: 4)",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="benchmarks/model-routing",
        help="Output directory (relative paths resolve against the repo root)",
    )
    parser.add_argument("--config", "-c", default=None, help="Path to config YAML")

    args = parser.parse_args()

    strategies = [part.strip() for part in args.strategies.split(",") if part.strip()]
    strategies = list(dict.fromkeys(strategies))
    if not strategies:
        parser.error(f"--strategies must name at least one of: {', '.join(_STRATEGY_MODELS)}")
    for strategy in strategies:
        if strategy not in _STRATEGY_MODELS:
            parser.error(
                f"--strategies: unknown strategy '{strategy}' "
                f"(choose from: {', '.join(_STRATEGY_MODELS)})"
            )
    args.strategies = strategies

    try:
        scout_subset(args.scouts)
    except ValueError as exc:
        parser.error(f"--scouts: {exc}")

    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    config = load_config(args.config)
    output_dir = resolve_output_dir(args.output)

    try:
        if not any(os.environ.get(env_var) for env_var in PROVIDER_ENV_VARS):
            raise MissingAPIKeyError(
                "model routing benchmark requires at least one provider key; "
                "set one of " + ", ".join(PROVIDER_ENV_VARS)
            )
        exit_code = asyncio.run(_run(args, config, output_dir))
    except MissingAPIKeyError as exc:
        print(f"\nMissingAPIKeyError: {exc}", file=sys.stderr)
        print("No run was started and no results were written.", file=sys.stderr)
        sys.exit(1)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
