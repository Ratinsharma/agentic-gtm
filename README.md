# Agentic GTM

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![tests](https://img.shields.io/badge/tests-passing-brightgreen.svg)](https://github.com/Ratinsharma/agentic-gtm/actions)
[![docs](https://img.shields.io/badge/docs-playbooks-blueviolet.svg)](./playbooks/)

> Multi-agent workflows and sales playbooks for GTM teams building with LLMs — including the EU AI Act objection playbook.

- **Who it's for:** Account executives, founders, and RevOps at AI companies selling into regulated markets.
- **What's inside:** Playbooks, a runnable Python research-swarm orchestrator with tests and CI, workflow/architecture docs, and planned benchmark experiments.
- **License:** Open source, MIT — fork it, adapt it, contribute back.

## Repository Map

| Path | What's there |
|------|--------------|
| [`playbooks/`](./playbooks/) | Sales playbooks: the [EU AI Act objection playbook](./playbooks/eu-ai-act-objection-playbook/README.md) (fifteen objections across six categories, MEDDPICC hooks, swarm prompts) and the [Ireland AE outbound sequence](./playbooks/ireland-ae-outbound-sequence.md). |
| [`orchestrator/`](./orchestrator/) | The Python package — scout → analyst → critic → synthesizer → GTM translator → evaluator pipeline, model router (Groq / Gemini / Anthropic / OpenRouter), config, cost monitoring, and API server. Run via `agentic-gtm-swarm` or `python -m orchestrator.run_swarm "your prompt"`. |
| [`research-swarm/`](./research-swarm/README.md) | Architecture docs, agent prompts, and dated sample outputs from the research swarm. |
| [`workflows/`](./workflows/) | Runnable workflow modules (`crm_sync.py`, `deal_stage_automation.py`) plus documented single-agent, multi-agent, and full-swarm patterns. |
| [`architectures/`](./architectures/README.md) | System designs as Mermaid diagrams: sales pipeline orchestrator, compliance review, Hermes delegation, plus framework comparisons (LangGraph, CrewAI, AutoGen). |
| [`benchmarks/`](./benchmarks/README.md) | Experiment designs (swarm size, framework comparison, model routing). Status: planned — first runs pending; no results yet. |
| [`tests/`](./tests/) | Pytest suite (unit + smoke tests) with a coverage gate; CI runs Ruff, tests, and a markdown relative-link check. |
| [`AUTHOR.md`](./AUTHOR.md) | Bio, background, self-reported career numbers, and contact. |

## Quick Start

Requires Python 3.10+.

```bash
git clone https://github.com/Ratinsharma/agentic-gtm.git
cd agentic-gtm

python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate

pip install -e ".[dev]"

cp .env.example .env
# Add at least one provider key (GROQ_API_KEY, GEMINI_API_KEY,
# ANTHROPIC_API_KEY, or OPENROUTER_API_KEY)

python -m orchestrator.run_swarm "your research prompt"
# or: agentic-gtm-swarm --help

pytest
```

Start with the [EU AI Act objection playbook](./playbooks/eu-ai-act-objection-playbook/README.md), then read [`research-swarm/README.md`](./research-swarm/README.md) for how the swarm fits together.

## Tools & Frameworks

**Used in code:**

- **Groq / Gemini / Anthropic / OpenRouter** — model providers wired into `orchestrator/models.py`
- **httpx, aiohttp, PyYAML, python-dotenv** — runtime dependencies (see `pyproject.toml`)

**Referenced in docs / architecture comparisons only** (not runtime dependencies): LangGraph, CrewAI, AutoGen, n8n, Hermes Agent.

## Status & Limits

This is a reference implementation, not a deployed product. Benchmarks are designed but not yet run; architecture docs are designs, not measured results. No deal-cycle impact claims are made here.

## Built By

Built by [Ratin Sharma](./AUTHOR.md) — background, career numbers, and contact live in [AUTHOR.md](./AUTHOR.md).

## License

[MIT](./LICENSE) — use it, fork it, build on it. Please don't claim you wrote the playbooks.

If any of this is useful to you, fork it and adapt it — PRs with corrections or new playbooks are welcome.
