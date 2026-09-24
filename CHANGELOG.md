# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

> Release entry dated **2026-09-23**. Version number to be assigned at release
> (packaging metadata currently declares `0.1.0` in `pyproject.toml`).

### Added

- **Packaging** — `pyproject.toml` with PEP 621 project metadata (`agentic-gtm`),
  console entry points, pytest/ruff/mypy configuration, and `requirements-dev.txt`
  for development tooling.
- **Test suite** — ~150 pytest tests (153 collected) across 15 modules under
  `tests/`: import smoke, config, API server unit, API auth policy, CRM stage
  maps, CRM API unit, deal stage automation, run-swarm unit, regulatory golden
  file, model router, missing-key behavior, schemas/tools, and swarm evaluator,
  plus shared fixtures in `conftest.py`.
- **CI workflows** — `.github/workflows/ci.yml` (pytest matrix across Python
  3.10/3.11/3.12, least-privilege `contents: read`, concurrency grouping) and
  `.github/workflows/links.yml` (link checker driven by
  `.github/scripts/check_links.py`), plus Dependabot config.
- **Security hardening** — API authentication policy for `api_server.py`,
  fail-closed behavior on missing API keys, `.env.example` for secret
  onboarding, `SECURITY.md` disclosure policy, and `.pre-commit-config.yaml`.
- **GDPR-compliant outbound playbook** — `playbooks/ireland-ae-outbound-sequence.md`
  rewritten for GDPR-compliant outbound (lawful basis, opt-out handling).
- **EU AI Act regulatory corrections** — `orchestrator/ireland_ai_act.py`
  corrected to Regulation 2026/1744: obligation applicability dates, article
  map, and penalty framework.
- **Real evaluator with quality gate** — `orchestrator/benchmarks/swarm_evaluator.py`
  replaces stub scoring with banded verdicts (REJECT through strong pass) and a
  quality gate on swarm runs.
- **Scout tools** — `orchestrator/tools/` package with web scouting tooling for
  GitHub and arXiv source collection.
- **CRM API integrations** — `integrations/` package with Salesforce and
  HubSpot API clients and `workflows/crm_sync.py` for stage synchronization.
- **Sequencer bridge** — `integrations/sequencer.py` and
  `sequences/ireland-ae-30day.yaml` connecting the playbook to outbound tooling.
- **Call block** — `playbooks/call-block.md` for discovery-call handling.
- **Enablement assets** — `enablement/` with role guides (AE, SDR, CSM), a
  30-60-90 ramp plan, certification quiz/sign-off, and a paste-anywhere index.
- **ROLLOUT.md** — phased deployment guide from pilot to production.
- **Playbooks infrastructure** — `playbooks/README.md` index,
  `playbooks/_TEMPLATE.md` authoring template, and
  `playbooks/outbound-import.md` import guide.
- **Benchmarks scripts** — `benchmarks/scripts/` runners
  (`run_framework_comparison.py`, `run_model_routing.py`,
  `run_swarm_size.py`) with shared harness `_common.py`, and result dirs for
  framework-comparison, model-routing, and swarm-size studies.
- **AUTHOR.md** — author background and contact page linked from the README.

### Changed

- Legal/content Phase 0: corrected the Ireland outbound framing to Irish S.I. 336/2011 Reg 13, added controller/DPO approval placeholders, replaced the invented non-MEDDPICC element with `Paper Process`, aligned the 15-objection/10-category taxonomy, removed unmeasured outcome claims, and added `playbooks/CLAIM-REGISTER.md`.
- Updated the README and rollout plan to position the repo as an EU AI Act Objection Copilot for AEs and a counsel-gated five-AE private-staging pilot.
- `requirements.txt` trimmed to runtime-only dependencies with bounded version
  pins; dev tooling moved to `requirements-dev.txt` and canonical metadata to
  `pyproject.toml`.
- CRM deal stage maps fixed so orchestrator stages map correctly to
  Salesforce/HubSpot pipeline stages.
- `README.md` rewritten product-first: what the product does and how to run it,
  with author detail moved to `AUTHOR.md`.
- Research outputs under `research-swarm/output/` relabeled as dated research
  samples rather than production findings.

### Removed

- Dead code: `orchestrator/patterns.py` (superseded by the
  `orchestrator/workflows/` single- and multi-agent pattern modules),
  `orchestrator/monitoring/cost.py`,
  `orchestrator/monitoring/evaluation.py`, and
  `orchestrator/ireland_gtm_playbook.py`.
- `linkedin-api` dependency (unmaintained, scraping-based) from
  `requirements.txt`.
- Fabricated claims and unverified statistics from research outputs and docs.

### Fixed

- Broken imports left behind after module removals and package reorganization
  (`__init__.py` exports across `orchestrator/`, `workflows/`, and `tests/`).
- Broken internal and external links (enforced by the new link-check CI job).
- Placeholder text in playbooks, enablement assets, and module docstrings.
- Typos, including "seperate" → "separate" and a log-level string typo.

[Unreleased]: https://github.com/Ratinsharma/agentic-gtm/commits/main
