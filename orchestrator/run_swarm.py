#!/usr/bin/env python3
"""
Multi-Agent Research Swarm Orchestrator
Runs the full scout → analyst → critic → synthesizer → GTM translator → evaluator pipeline.
"""
import asyncio
import json
import logging
import sys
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
from orchestrator.config import load_config
from orchestrator.models import ModelRouter

logger = logging.getLogger(__name__)


async def run_swarm(research_prompt: str, output_dir: str, config: dict | None = None):
    """Execute the full research swarm pipeline."""
    config = config or load_config()
    model_router = ModelRouter(config)
    try:
        return await _run_pipeline(model_router, research_prompt, output_dir)
    finally:
        close = getattr(model_router, "close", None)
        if callable(close):
            await close()


async def _run_pipeline(model_router: ModelRouter, research_prompt: str, output_dir: str):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d")
    run_id = f"{timestamp}-{uuid.uuid4().hex[:8]}"
    run_dir = output_path / f"{run_id}-{research_prompt[:50].replace(' ', '-')}"
    run_dir.mkdir(parents=True, exist_ok=True)

    logger.info("🐝 Research Swarm starting: %s", research_prompt)
    logger.info("📁 Output: %s", run_dir)

    failures: list[str] = []

    # Wave 1: Scouts (parallel)
    logger.info("\n=== WAVE 1: SCOUTS (Parallel) ===")
    scouts = [
        GitHubScout(model_router),
        arXivScout(model_router),
        ProductHuntScout(model_router),
        BlogScout(model_router),
    ]
    scout_tasks = [scout.run(research_prompt) for scout in scouts]
    scout_results = await asyncio.gather(*scout_tasks, return_exceptions=True)
    scout_outputs: list[Any] = []
    for scout, result in zip(scouts, scout_results, strict=True):
        if isinstance(result, Exception):
            logger.error("  ❌ %s failed: %s", scout.name, result)
            scout_outputs.append({"agent": scout.name, "error": str(result)})
            failures.append(f"{scout.name}: {result}")
        elif isinstance(result, dict) and result.get("error"):
            logger.error("  ❌ %s failed: %s", scout.name, result["error"])
            scout_outputs.append(result)
            failures.append(f"{scout.name}: {result['error']}")
        else:
            logger.info("  ✅ %s completed", scout.name)
            scout_outputs.append(result)

    with open(run_dir / "wave1_scouts.json", "w") as f:
        json.dump(scout_outputs, f, indent=2, default=str)

    # Wave 2: Analysts (parallel)
    logger.info("\n=== WAVE 2: ANALYSTS (Parallel) ===")
    analysts = [
        PatternAnalyst(model_router),
        GapAnalyst(model_router),
    ]
    analyst_tasks = [
        analyst.run(scout_outputs, research_prompt) for analyst in analysts
    ]
    analyst_results = await asyncio.gather(*analyst_tasks, return_exceptions=True)
    analyst_outputs: list[Any] = []
    for analyst, result in zip(analysts, analyst_results, strict=True):
        if isinstance(result, Exception):
            logger.error("  ❌ %s failed: %s", analyst.name, result)
            analyst_outputs.append({"agent": analyst.name, "error": str(result)})
            failures.append(f"{analyst.name}: {result}")
        elif isinstance(result, dict) and result.get("error"):
            logger.error("  ❌ %s failed: %s", analyst.name, result["error"])
            analyst_outputs.append(result)
            failures.append(f"{analyst.name}: {result['error']}")
        else:
            logger.info("  ✅ %s completed", analyst.name)
            analyst_outputs.append(result)

    with open(run_dir / "wave2_analysts.json", "w") as f:
        json.dump(analyst_outputs, f, indent=2, default=str)

    # Wave 3: Critics (parallel)
    logger.info("\n=== WAVE 3: CRITICS (Parallel) ===")
    critics = [
        QualityCritic(model_router),
        CommercialCritic(model_router),
    ]
    critic_tasks = [
        critic.run(scout_outputs, analyst_outputs, research_prompt)
        for critic in critics
    ]
    critic_results = await asyncio.gather(*critic_tasks, return_exceptions=True)
    critic_outputs: list[Any] = []
    for critic, result in zip(critics, critic_results, strict=True):
        if isinstance(result, Exception):
            logger.error("  ❌ %s failed: %s", critic.name, result)
            critic_outputs.append({"agent": critic.name, "error": str(result)})
            failures.append(f"{critic.name}: {result}")
        elif isinstance(result, dict) and result.get("error"):
            logger.error("  ❌ %s failed: %s", critic.name, result["error"])
            critic_outputs.append(result)
            failures.append(f"{critic.name}: {result['error']}")
        else:
            logger.info("  ✅ %s completed", critic.name)
            critic_outputs.append(result)

    with open(run_dir / "wave3_critics.json", "w") as f:
        json.dump(critic_outputs, f, indent=2, default=str)

    # Wave 4: Synthesizer
    logger.info("\n=== WAVE 4: SYNTHESIZER ===")
    synthesizer = Synthesizer(model_router)
    try:
        synth_result = await synthesizer.run(
            scout_outputs, analyst_outputs, critic_outputs, research_prompt
        )
    except Exception as e:
        print(f"❌ Swarm failed at Synthesizer: {e}", file=sys.stderr)
        sys.exit(1)
    with open(run_dir / "wave4_synthesis.json", "w") as f:
        json.dump(synth_result, f, indent=2, default=str)
    logger.info("  ✅ Synthesizer completed")

    # Wave 5: GTM Translator
    logger.info("\n=== WAVE 5: GTM TRANSLATOR ===")
    translator = GTMTranslator(model_router)
    try:
        gtm_result = await translator.run(synth_result, research_prompt)
    except Exception as e:
        print(f"❌ Swarm failed at GTM Translator: {e}", file=sys.stderr)
        sys.exit(1)
    with open(run_dir / "wave5_gtm_translation.json", "w") as f:
        json.dump(gtm_result, f, indent=2, default=str)
    logger.info("  ✅ GTM Translator completed")

    # Wave 6: Evaluator
    logger.info("\n=== WAVE 6: EVALUATOR ===")
    evaluator = Evaluator(model_router)
    try:
        eval_result = await evaluator.run(gtm_result, research_prompt)
    except Exception as e:
        print(f"❌ Swarm failed at Evaluator: {e}", file=sys.stderr)
        sys.exit(1)
    gtm_text = gtm_result.get("findings") if isinstance(gtm_result, dict) else None
    if not isinstance(gtm_text, str) or not gtm_text.strip():
        gtm_text = json.dumps(gtm_result, default=str)
    quality = SwarmEvaluator().evaluate(run_id=run_id, gtm_output=gtm_text)

    combined_eval = dict(quality)
    combined_eval["judge_result"] = (
        eval_result if isinstance(eval_result, dict) else {"error": str(eval_result)}
    )

    with open(run_dir / "wave6_evaluation.json", "w") as f:
        json.dump(combined_eval, f, indent=2, default=str)
    logger.info(
        "  ✅ Evaluator completed: average=%.2f verdict=%s",
        quality["average"],
        quality["verdict"],
    )

    # Save combined output
    full_output = {
        "timestamp": timestamp,
        "run_id": run_id,
        "prompt": research_prompt,
        "scouts": scout_outputs,
        "analysts": analyst_outputs,
        "critics": critic_outputs,
        "synthesis": synth_result,
        "gtm_translation": gtm_result,
        "evaluation": combined_eval,
    }
    with open(run_dir / "full_output.json", "w") as f:
        json.dump(full_output, f, indent=2, default=str)

    if failures:
        print(f"\n❌ Swarm failed with {len(failures)} agent error(s):", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        print(f"Partial results saved to: {run_dir}", file=sys.stderr)
        sys.exit(1)

    if quality["verdict"] == "REJECT":
        print(
            f"\n❌ Quality gate REJECTED the GTM output "
            f"(average {quality['average']:.2f}/5.0):",
            file=sys.stderr,
        )
        for dim, score in quality["scores"].items():
            print(f"  - {dim}: {score:.1f}/5.0", file=sys.stderr)
        print(f"Evaluation saved for provenance to: {run_dir}", file=sys.stderr)
        sys.exit(2)

    if quality["verdict"] == "RETURN":
        print(
            f"\n⚠️  Quality gate RETURNED the GTM output for revision "
            f"(average {quality['average']:.2f}/5.0); proceeding."
        )

    print(f"\n✅ Swarm complete. Results saved to: {run_dir}")
    return full_output


def main() -> None:
    """CLI entry point for the `agentic-gtm-swarm` console script."""
    import argparse

    parser = argparse.ArgumentParser(description="Multi-Agent Research Swarm")
    parser.add_argument("prompt", help="Research prompt")
    parser.add_argument("--output", "-o", default="../research-swarm/output",
                        help="Output directory")
    parser.add_argument("--config", "-c", default=None,
                        help="Path to config YAML")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        stream=sys.stdout,
    )
    config = load_config(args.config) if args.config else load_config()

    asyncio.run(run_swarm(args.prompt, args.output, config))


if __name__ == "__main__":
    main()
