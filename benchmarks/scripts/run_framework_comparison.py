#!/usr/bin/env python3
"""Experiment 2: framework comparison — honest scope.

Only the internal orchestrator (scouts -> analysts -> critics -> synthesizer
-> GTM translator -> evaluator) exists in this repo. Cross-framework
comparison against LangGraph, CrewAI, and AutoGen is explicitly OUT OF SCOPE:
those frameworks are not installed here and the research-swarm pattern has
not been reimplemented in them. This script therefore measures what is
actually measurable today: one full pipeline run with per-wave wall time
(time.perf_counter), token, and cost accounting (ModelRouter cost tracking from
``orchestrator/pricing.json``; unverified prices are ``unknown``, not zero), scored with the
deterministic SwarmEvaluator.

The methodology's developer-experience and maintainability dimensions remain
manual judgments; they are not scriptable and are not faked here. When real
framework ports land, extend this script with a ``--framework`` flag and run
them side by side — do not fabricate results for frameworks that were not run.

Results: benchmarks/framework-comparison/<run_id>.json (raw run record) plus
waves.csv (one row per wave, plus a TOTAL row carrying the quality score).

Requires API keys for every provider used by the configured model tiers
(repo default: GROQ_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY — see
.env.example). Missing keys raise MissingAPIKeyError before any LLM call is
made: no fake runs, no fabricated results. The run makes real, billable calls.

Usage (from the repo root):
    python benchmarks/scripts/run_framework_comparison.py "your research prompt"
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from benchmarks.scripts._common import (  # noqa: E402
    PIPELINE_TIERS,
    MissingAPIKeyError,
    ModelRouter,
    require_api_keys,
    resolve_output_dir,
    run_pipeline_with_scouts,
    scout_subset,
    write_csv,
    write_json,
)
from orchestrator.config import load_config  # noqa: E402

WAVE_FIELDS = [
    "run_id",
    "wave",
    "agents",
    "wall_time_s",
    "tokens",
    "cost_usd",
    "average_score",
    "verdict",
    "errors",
]


async def _run(args: argparse.Namespace, config: dict, output_dir: Path) -> int:
    print(f"=== Experiment 2: internal orchestrator baseline — prompt: {args.prompt} ===")
    print("NOTE: this makes real, billable LLM API calls.")
    model_router = ModelRouter(config)
    try:
        result = await run_pipeline_with_scouts(model_router, args.prompt, args.scouts)
    finally:
        await model_router.close()

    write_json(output_dir / f"{result['run_id']}.json", result)

    wave_rows: list[dict] = []
    for wave in result["waves"]:
        wave_rows.append(
            {
                "run_id": result["run_id"],
                "wave": wave["wave"],
                "agents": "; ".join(wave["agents"]),
                "wall_time_s": wave["wall_time_s"],
                "tokens": wave["tokens"],
                "cost_usd": wave["cost_usd"],
                "average_score": "",
                "verdict": "",
                "errors": "; ".join(wave["errors"]),
            }
        )
    totals = result["totals"]
    wave_rows.append(
        {
            "run_id": result["run_id"],
            "wave": "TOTAL",
            "agents": f"all {sum(len(w['agents']) for w in result['waves'])} agent(s)",
            "wall_time_s": totals["wall_time_s"],
            "tokens": totals["tokens"],
            "cost_usd": totals["cost_usd"],
            "average_score": result["evaluation"]["average"],
            "verdict": result["evaluation"]["verdict"],
            "errors": "; ".join(result["failures"]),
        }
    )

    csv_path = output_dir / "waves.csv"
    write_csv(csv_path, WAVE_FIELDS, wave_rows)
    print("\nPer-wave timing / tokens / cost:")
    for row in wave_rows:
        print(
            f"  {row['wave']:<22} wall={row['wall_time_s']}s  "
            f"tokens={row['tokens']}  cost=${row['cost_usd']}"
        )
    print(f"\nQuality: {result['evaluation']['average']}/5.0 ({result['evaluation']['verdict']})")
    print(f"\nResults written to: {output_dir}")

    if result["status"] != "ok":
        print(
            f"\nRun completed with {len(result['failures'])} agent error(s); "
            "see waves.csv and the raw JSON.",
            file=sys.stderr,
        )
        for failure in result["failures"]:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Experiment 2: internal-orchestrator baseline with per-wave "
            "timing/cost/tokens (real run; requires API keys)"
        )
    )
    parser.add_argument("prompt", help="Research prompt for the pipeline run")
    parser.add_argument(
        "--scouts",
        type=int,
        default=4,
        help="Scout count, 1-4 (default: 4)",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="benchmarks/framework-comparison",
        help="Output directory (relative paths resolve against the repo root)",
    )
    parser.add_argument("--config", "-c", default=None, help="Path to config YAML")

    args = parser.parse_args()

    try:
        scout_subset(args.scouts)
    except ValueError as exc:
        parser.error(f"--scouts: {exc}")

    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    config = load_config(args.config)
    output_dir = resolve_output_dir(args.output)

    try:
        require_api_keys(config, PIPELINE_TIERS)
        exit_code = asyncio.run(_run(args, config, output_dir))
    except MissingAPIKeyError as exc:
        print(f"\nMissingAPIKeyError: {exc}", file=sys.stderr)
        print("No run was started and no results were written.", file=sys.stderr)
        sys.exit(1)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
