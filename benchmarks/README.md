# Planned experiments (not run)

Planned experiments — no runs yet; no raw data exists. Status: pending first run.

The runner scripts below are real: each one executes the research pipeline against live provider APIs, scores the output with the deterministic evaluator (`orchestrator/benchmarks/swarm_evaluator.py`), and writes raw results to disk. They require API keys (see `.env.example`) and fail fast with `MissingAPIKeyError` when keys are missing — no fake or synthetic runs are ever produced. Runs make real, billable LLM calls. Cost figures are the ModelRouter's flat-rate estimates (`cost_per_1m` applied to total tokens), not provider billing.

**Requirements:** Python 3.10+ with the project dependencies installed (`pip install -e ".[dev]"`), plus provider API keys in `.env` (copied from `.env.example`).

## Experiments

### Experiment 1: Swarm Size vs. Quality
**Question:** Does adding more scout agents improve output quality of the research swarm?

**Methodology:** Run the research pipeline on the same prompt with 1, 2, and 4 scout configurations and measure output quality (evaluator score), cost, and latency per configuration. Honest scope note: the repo implements exactly 4 scout classes (GitHub, arXiv, Product Hunt, Blog), so the sweep is 1/2/4 — the original 3/6/12/18 sketch needs more scout classes to exist first. Missing agent errors are recorded in the results, never swallowed.

**Hypothesis:** Diminishing returns past 6 scouts for most GTM research prompts. (the current sweep cannot test past 4 scouts yet)

**Run:** `python benchmarks/scripts/run_swarm_size.py "your research prompt" --sizes 1,2,4`
**Results will be written to:** `benchmarks/swarm-size/` (raw per-run JSON + `summary.csv`)
**Status:** PLANNED — script ready, awaiting first run

### Experiment 2: Framework Comparison
**Question:** How do Hermes, LangGraph, CrewAI, and AutoGen compare on the same multi-agent task?

**Methodology (honest scope):** Only the internal orchestrator exists today, so the script measures what is measurable: one full pipeline run with per-wave timing, token, and cost accounting (from ModelRouter cost tracking; wall clock via `time.perf_counter`), scored with the deterministic evaluator. Cross-framework comparison (LangGraph/CrewAI/AutoGen) is out of scope until those frameworks are installed and the pattern is reimplemented in them — the script does not fabricate numbers for frameworks that were not run. The methodology's developer-experience and maintainability dimensions remain manual judgments.

**Run:** `python benchmarks/scripts/run_framework_comparison.py "your research prompt"`
**Results will be written to:** `benchmarks/framework-comparison/` (raw run JSON + `waves.csv`)
**Status:** PLANNED — internal-orchestrator baseline ready; cross-framework runs pending

### Experiment 3: Model Routing Optimization
**Question:** What's the optimal model routing strategy (cheap for scouts, strong for synthesis)?

**Methodology:** Run the same prompt through the full pipeline under four routing strategies — `default` (groq scouts / gemini analysts / anthropic synthesis, the repo default), `all-cheap` (groq everywhere), `all-mid` (gemini everywhere), `all-strong` (anthropic everywhere) — and measure quality per dollar (latency / cost / evaluator score per strategy). A strategy only runs if every provider it uses has a key; strategies with missing keys are recorded as SKIPPED rows naming the env var, never fabricated.

**Hypothesis:** Groq gpt-oss-20b for scouts + Claude Sonnet for synthesis gives best quality/cost ratio. (the `default` strategy tests this directly against the all-single-provider baselines)

**Run:** `python benchmarks/scripts/run_model_routing.py "your research prompt"`
**Results will be written to:** `benchmarks/model-routing/` (raw per-strategy JSON + `strategies.csv`)
**Status:** PLANNED — script ready, awaiting first run

---

## How to Contribute a Benchmark

1. Design an experiment (question, hypothesis, methodology)
2. Make it reproducible (include all scripts, configs, and data)
3. Submit a PR with raw results and your analysis
4. Tag it with relevant categories
