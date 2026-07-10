# Benchmark Experiments

All benchmarks are reproducible. Each experiment includes: setup, methodology, raw data, and analysis.

## Experiments

### Experiment 1: Swarm Size vs. Quality
**Question:** Does adding more scout agents improve output quality of the research swarm?

**Methodology:** Run the research swarm with 3, 6, 12, and 18 scout agents on the same prompt. Measure output quality (evaluator score), cost, and latency.

**Hypothesis:** Diminishing returns past 6 scouts for most GTM research prompts.

**Setup:** See `/benchmarks/swarm-size/`
**Status:** Pending first run

### Experiment 2: Framework Comparison
**Question:** How do Hermes, LangGraph, CrewAI, and AutoGen compare on the same multi-agent task?

**Methodology:** Implement the research swarm pattern in each framework. Run on the same prompt. Measure: quality, cost, latency, developer experience, and maintainability.

**Setup:** See `/benchmarks/framework-comparison/`
**Status:** Pending first run

### Experiment 3: Model Routing Optimization
**Question:** What's the optimal model routing strategy (cheap for scouts, strong for synthesis)?

**Methodology:** Run the swarm with different model combinations. Measure quality per dollar.

**Hypothesis:** Groq gpt-oss-20b for scouts + Claude Sonnet for synthesis gives best quality/cost ratio.

**Setup:** See `/benchmarks/model-routing/`
**Status:** Pending first run

---

## How to Contribute a Benchmark

1. Design an experiment (question, hypothesis, methodology)
2. Make it reproducible (include all scripts, configs, and data)
3. Submit a PR with raw results and your analysis
4. Tag it with relevant categories
