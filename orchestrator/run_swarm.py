#!/usr/bin/env python3
"""
Multi-Agent Research Swarm Orchestrator
Runs the full scout → analyst → critic → synthesizer → GTM translator → evaluator pipeline.
"""
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.agents import (
    GitHubScout, arXivScout, ProductHuntScout, BlogScout,
    PatternAnalyst, GapAnalyst,
    QualityCritic, CommercialCritic,
    Synthesizer, GTMTranslator, Evaluator
)
from orchestrator.models import ModelRouter
from orchestrator.config import load_config


async def run_swarm(research_prompt: str, output_dir: str, config: dict = None):
    """Execute the full research swarm pipeline."""
    config = config or load_config()
    model_router = ModelRouter(config)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d")
    run_dir = output_path / f"{timestamp}-{research_prompt[:50].replace(' ', '-')}"
    run_dir.mkdir(parents=True, exist_ok=True)

    print(f"🐝 Research Swarm starting: {research_prompt}")
    print(f"📁 Output: {run_dir}")

    # Wave 1: Scouts (parallel)
    print("\n=== WAVE 1: SCOUTS (Parallel) ===")
    scouts = [
        GitHubScout(model_router),
        arXivScout(model_router),
        ProductHuntScout(model_router),
        BlogScout(model_router),
    ]
    scout_tasks = [scout.run(research_prompt) for scout in scouts]
    scout_results = await asyncio.gather(*scout_tasks, return_exceptions=True)
    scout_outputs = []
    for scout, result in zip(scouts, scout_results):
        if isinstance(result, Exception):
            print(f"  ❌ {scout.name} failed: {result}")
            scout_outputs.append({"agent": scout.name, "error": str(result)})
        else:
            print(f"  ✅ {scout.name} completed")
            scout_outputs.append(result)

    with open(run_dir / "wave1_scouts.json", "w") as f:
        json.dump(scout_outputs, f, indent=2, default=str)

    # Wave 2: Analysts (parallel)
    print("\n=== WAVE 2: ANALYSTS (Parallel) ===")
    analysts = [
        PatternAnalyst(model_router),
        GapAnalyst(model_router),
    ]
    analyst_tasks = [
        analyst.run(scout_outputs, research_prompt) for analyst in analysts
    ]
    analyst_results = await asyncio.gather(*analyst_tasks, return_exceptions=True)
    analyst_outputs = []
    for analyst, result in zip(analysts, analyst_results):
        if isinstance(result, Exception):
            print(f"  ❌ {analyst.name} failed: {result}")
            analyst_outputs.append({"agent": analyst.name, "error": str(result)})
        else:
            print(f"  ✅ {analyst.name} completed")
            analyst_outputs.append(result)

    with open(run_dir / "wave2_analysts.json", "w") as f:
        json.dump(analyst_outputs, f, indent=2, default=str)

    # Wave 3: Critics (parallel)
    print("\n=== WAVE 3: CRITICS (Parallel) ===")
    critics = [
        QualityCritic(model_router),
        CommercialCritic(model_router),
    ]
    critic_tasks = [
        critic.run(scout_outputs, analyst_outputs, research_prompt)
        for critic in critics
    ]
    critic_results = await asyncio.gather(*critic_tasks, return_exceptions=True)
    critic_outputs = []
    for critic, result in zip(critics, critic_results):
        if isinstance(result, Exception):
            print(f"  ❌ {critic.name} failed: {result}")
            critic_outputs.append({"agent": critic.name, "error": str(result)})
        else:
            print(f"  ✅ {critic.name} completed")
            critic_outputs.append(result)

    with open(run_dir / "wave3_critics.json", "w") as f:
        json.dump(critic_outputs, f, indent=2, default=str)

    # Wave 4: Synthesizer
    print("\n=== WAVE 4: SYNTHESIZER ===")
    synthesizer = Synthesizer(model_router)
    synth_result = await synthesizer.run(
        scout_outputs, analyst_outputs, critic_outputs, research_prompt
    )
    with open(run_dir / "wave4_synthesis.json", "w") as f:
        json.dump(synth_result, f, indent=2, default=str)
    print("  ✅ Synthesizer completed")

    # Wave 5: GTM Translator
    print("\n=== WAVE 5: GTM TRANSLATOR ===")
    translator = GTMTranslator(model_router)
    gtm_result = await translator.run(synth_result, research_prompt)
    with open(run_dir / "wave5_gtm_translation.json", "w") as f:
        json.dump(gtm_result, f, indent=2, default=str)
    print("  ✅ GTM Translator completed")

    # Wave 6: Evaluator
    print("\n=== WAVE 6: EVALUATOR ===")
    evaluator = Evaluator(model_router)
    eval_result = await evaluator.run(gtm_result, research_prompt)
    with open(run_dir / "wave6_evaluation.json", "w") as f:
        json.dump(eval_result, f, indent=2, default=str)
    print("  ✅ Evaluator completed")

    # Save combined output
    full_output = {
        "timestamp": timestamp,
        "prompt": research_prompt,
        "scouts": scout_outputs,
        "analysts": analyst_outputs,
        "critics": critic_outputs,
        "synthesis": synth_result,
        "gtm_translation": gtm_result,
        "evaluation": eval_result,
    }
    with open(run_dir / "full_output.json", "w") as f:
        json.dump(full_output, f, indent=2, default=str)

    print(f"\n✅ Swarm complete. Results saved to: {run_dir}")
    return full_output


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Multi-Agent Research Swarm")
    parser.add_argument("prompt", help="Research prompt")
    parser.add_argument("--output", "-o", default="../research-swarm/output",
                        help="Output directory")
    parser.add_argument("--config", "-c", default=None,
                        help="Path to config YAML")

    args = parser.parse_args()
    config = load_config(args.config) if args.config else load_config()

    asyncio.run(run_swarm(args.prompt, args.output, config))
