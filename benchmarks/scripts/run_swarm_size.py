#!/usr/bin/env python3
"""Experiment 1: swarm size vs. quality / cost / latency.

Runs the research pipeline on the same prompt at 1, 2, and 4 scout
configurations by instantiating agent subsets directly via asyncio —
``orchestrator.run_swarm._run_pipeline`` hard-codes 4 scouts, so the only
honest sweep available today is 1/2/4 (the repo implements exactly 4 scout
classes: GitHub, arXiv, Product Hunt, Blog; the 3/6/12/18 sketch in the
README needs more scout classes to exist first).

Each configuration's GTM output is scored with
orchestrator.benchmarks.swarm_evaluator.SwarmEvaluator (deterministic rubric,
APPROVED / RETURN / REJECT). Raw per-run JSON plus a summary CSV are written
to benchmarks/swarm-size/. ``summary.csv`` always reflects the latest sweep;
historical sweeps stay preserved in the per-run JSON files.

Requires API keys for every provider used by the configured model tiers
(repo default: GROQ_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY — see
.env.example). Missing keys raise MissingAPIKeyError before any LLM call is
made: no fake runs, no fabricated results. Runs make real, billable calls.

Usage (from the repo root):
    python benchmarks/scripts/run_swarm_size.py "your research prompt"
    python benchmarks/scripts/run_swarm_size.py "your prompt" --sizes 1,2,4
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

SUMMARY_FIELDS = [
    "size",
    "scouts",
    "run_id",
    "status",
    "wall_time_s",
    "cost_usd",
    "tokens",
    "average_score",
    "verdict",
    "gtm_text_chars",
    "agent_failures",
]


async def _run(args: argparse.Namespace, config: dict, output_dir: Path) -> int:
    print(f"=== Experiment 1: swarm size sweep — prompt: {args.prompt} ===")
    print("NOTE: this makes real, billable LLM API calls.")
    rows: list[dict] = []
    for size in args.sizes:
        print(f"\n--- Configuration: {size} scout(s) ---")
        model_router = ModelRouter(config)
        try:
            result = await run_pipeline_with_scouts(model_router, args.prompt, size)
        finally:
            await model_router.close()

        write_json(output_dir / f"{result['run_id']}-{size}-scouts.json", result)
        row = {
            "size": size,
            "scouts": "; ".join(result["scouts_used"]),
            "run_id": result["run_id"],
            "status": result["status"],
            "wall_time_s": result["totals"]["wall_time_s"],
            "cost_usd": result["totals"]["cost_usd"],
            "tokens": result["totals"]["tokens"],
            "average_score": result["evaluation"]["average"],
            "verdict": result["evaluation"]["verdict"],
            "gtm_text_chars": result["gtm_text_chars"],
            "agent_failures": "; ".join(result["failures"]),
        }
        rows.append(row)
        print(
            f"  run_id={row['run_id']}  status={row['status']}  "
            f"wall={row['wall_time_s']}s  cost=${row['cost_usd']}  "
            f"tokens={row['tokens']}  score={row['average_score']}/5  "
            f"verdict={row['verdict']}"
        )
        if row["agent_failures"]:
            print(f"  agent failures: {row['agent_failures']}")

    summary_path = output_dir / "summary.csv"
    write_csv(summary_path, SUMMARY_FIELDS, rows)
    print(f"\nSummary written to: {summary_path}")
    print("Raw per-run JSON written alongside; historical sweeps are preserved.")

    failed = [row for row in rows if row["status"] != "ok"]
    if failed:
        print(
            f"\n{len(failed)} configuration(s) completed with agent errors; "
            "see the CSV and raw JSON.",
            file=sys.stderr,
        )
        return 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Experiment 1: swarm size vs. quality/cost/latency "
            "(real pipeline runs; requires API keys)"
        )
    )
    parser.add_argument("prompt", help="Research prompt given to every configuration")
    parser.add_argument(
        "--sizes",
        default="1,2,4",
        help="Comma-separated scout counts, 1-4 (default: 1,2,4)",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="benchmarks/swarm-size",
        help="Output directory (relative paths resolve against the repo root)",
    )
    parser.add_argument("--config", "-c", default=None, help="Path to config YAML")

    args = parser.parse_args()

    try:
        sizes = [int(part.strip()) for part in args.sizes.split(",") if part.strip()]
    except ValueError:
        parser.error("--sizes must be a comma-separated list of integers, e.g. 1,2,4")
    sizes = list(dict.fromkeys(sizes))
    if not sizes:
        parser.error("--sizes must name at least one scout count")
    for size in sizes:
        try:
            scout_subset(size)
        except ValueError as exc:
            parser.error(f"--sizes: {exc}")
    args.sizes = sizes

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
