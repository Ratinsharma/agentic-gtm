# Agentic GTM

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![tests](https://img.shields.io/badge/tests-passing-brightgreen.svg)](https://github.com/Ratinsharma/agentic-gtm/actions)
[![docs](https://img.shields.io/badge/docs-playbooks-blueviolet.svg)](./playbooks/)

> An EU AI Act Objection Copilot for AEs: playbooks, research workflows, and qualification support for handling EU AI Act objections while counsel remains the decision-maker.

- **Who it's for:** AEs selling AI-enabled B2B software into European organisations.
- **What's inside:** A keyboard-first objection web app backed by 15 versioned objection cards, tests, evaluation datasets, workflow/architecture docs, and the offline research swarm.
- **License:** Open source, MIT — fork it, adapt it, contribute back.

## Repository Map

| Path | What's there |
|------|--------------|
| [`playbooks/`](./playbooks/) | Sales playbooks: the [EU AI Act objection playbook](./playbooks/eu-ai-act-objection-playbook/README.md) (15 objections across 10 categories using stable IDs 1.1 through 10.1, MEDDPICC hooks, swarm prompts) and the [Ireland AE outbound sequence](./playbooks/ireland-ae-outbound-sequence.md). |
| [`orchestrator/`](./orchestrator/) | The private Objection Copilot runtime: approved-card routing, session auth, pilot persistence, and the Render entrypoint. The historical research swarm remains available offline. |
| [`research-swarm/`](./research-swarm/README.md) | Architecture docs, agent prompts, and dated sample outputs from the research swarm. |
| [`workflows/`](./workflows/) | Runnable workflow modules (`crm_sync.py`, `deal_stage_automation.py`) plus documented single-agent, multi-agent, and full-swarm patterns. |
| [`architectures/`](./architectures/README.md) | System designs as Mermaid diagrams: sales pipeline orchestrator, compliance review, Hermes delegation, plus framework comparisons (LangGraph, CrewAI, AutoGen). |
| [`benchmarks/`](./benchmarks/README.md) | Experiment designs (swarm size, framework comparison, model routing). Status: planned — first runs pending; no results yet. |
| [`tests/`](./tests/) | Pytest suite covering approved cards, web auth/CSRF, privacy controls, CRM hardening, evaluation gates, and import smoke tests. |
| [`web/`](./web/) | Keyboard-first private pilot UI: paste an objection, review the source-backed draft, copy the response, and record a next step. |
| [`render.yaml`](./render.yaml) | Private Render web service and PostgreSQL deployment template. |
| [`AUTHOR.md`](./AUTHOR.md) | Bio, background, self-reported career numbers, and contact. |

## Quick Start

Requires Python 3.10+.

```bash
git clone https://github.com/Ratinsharma/agentic-gtm.git
cd agentic-gtm

python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate

pip install -e ".[dev]"
cp .env.example .env  # macOS/Linux; Windows PowerShell: Copy-Item .env.example .env

pytest
agentic-gtm-copilot
```

The private web app is available at `http://127.0.0.1:8080`. Set `PILOT_ACCESS_CODE`, `SESSION_SECRET`, and `PILOT_EMAILS` in `.env` before signing in. The product path uses approved objection cards and does not require an LLM key. The historical research swarm still requires provider keys:

```bash
python -m orchestrator.run_swarm "your research prompt"
```

Start with the [EU AI Act objection playbook](./playbooks/eu-ai-act-objection-playbook/README.md), then read [`research-swarm/README.md`](./research-swarm/README.md) for the offline research workflow.

## Tools & Frameworks

**Used in code:**

- **Groq / Gemini / Anthropic / OpenRouter** — model providers wired into `orchestrator/models.py`
- **httpx, aiohttp, PyYAML, python-dotenv** — runtime dependencies (see `pyproject.toml`)

**Referenced in docs / architecture comparisons only** (not runtime dependencies): LangGraph, CrewAI, AutoGen, n8n, Hermes Agent.

## Status & Limits

This is a reference implementation with a private pilot surface, not a deployed product. The live external pilot is counsel-gated: no external pilot, production use, or live personal-data processing starts until counsel approves the controller identity, privacy notice, channel rules, and compliance representations. It is not production-ready. Benchmarks are designed but not yet run; architecture docs are designs, not measured results. No deal-cycle impact claims are made here.

The claim inventory is [`playbooks/CLAIM-REGISTER.md`](./playbooks/CLAIM-REGISTER.md). Pilot privacy and terms drafts are [`playbooks/PRIVACY-NOTICE-DRAFT.md`](./playbooks/PRIVACY-NOTICE-DRAFT.md) and [`playbooks/PILOT-TERMS-DRAFT.md`](./playbooks/PILOT-TERMS-DRAFT.md); both remain counsel-gated drafts.

## Built By

Built by [Ratin Sharma](./AUTHOR.md) — background, career numbers, and contact live in [AUTHOR.md](./AUTHOR.md).

## License

[MIT](./LICENSE) — use it, fork it, build on it. Please don't claim you wrote the playbooks.

If any of this is useful to you, fork it and adapt it — PRs with corrections or new playbooks are welcome.
