# Agentic GTM

[![CI](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/ci.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/ci.yml)
[![Links](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/links.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/links.yml)
[![Security](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/security.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)

> An EU AI Act Objection Copilot for AEs: 15 versioned objection cards, a keyboard-first
> pilot web app, and the offline research swarm that keeps the playbooks current.
> Sales enablement only — not legal advice, and not a classification tool.

- **Who it's for:** AEs selling AI-enabled B2B software into European organisations.
- **What's inside:** 15 sourced objection cards, a deterministic LLM-free drafting path, a
  keyboard-only pilot UI, the eval corpus and gates, and the offline research swarm.
- **Not inside:** a deployed product, a compliance certificate, or any measured outcome.
- **License:** MIT — fork it, adapt it, contribute back.

## Start here

| If you want to… | Go to |
|-----------------|-------|
| Understand the product | [Objection playbook](./playbooks/eu-ai-act-objection-playbook/README.md) |
| Run the pilot app locally | [Quick Start](#quick-start) below |
| Understand how it works | [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) |
| Know what is **not** ready | [`docs/READINESS.md`](./docs/READINESS.md) |
| Fix something that broke | [`docs/TROUBLESHOOTING.md`](./docs/TROUBLESHOOTING.md) |
| Check the claims | [`playbooks/CLAIM-REGISTER.md`](./playbooks/CLAIM-REGISTER.md) |
| Contribute | [`CONTRIBUTING.md`](./CONTRIBUTING.md) |

## Repository map

| Path | What's there |
|------|--------------|
| [`orchestrator/`](./orchestrator/) | The Objection Copilot runtime: [`objection_copilot/`](./orchestrator/objection_copilot/) holds the 15 approved cards, the deterministic selection service, and the schemas; [`web_app.py`](./orchestrator/web_app.py) is the aiohttp entrypoint; [`pilot_auth.py`](./orchestrator/pilot_auth.py) and [`pilot_store.py`](./orchestrator/pilot_store.py) are the invite gate and persistence. The historical research swarm (`models.py`, `run_swarm.py`, `tools/`, `workflows/`, `benchmarks/`) remains available offline. |
| [`orchestrator/evals/`](./orchestrator/evals/) | The 15-objection taxonomy, the generated eval corpus and splits, the adversarial fixtures, the calibration harness, and the quality gates. |
| [`web/`](./web/) | The keyboard-first pilot UI. No framework, no build step, no inline script. |
| [`playbooks/`](./playbooks/) | The [EU AI Act objection playbook](./playbooks/eu-ai-act-objection-playbook/README.md) (15 objections, 10 categories, stable IDs 1.1–10.1, MEDDPICC hooks), the [Ireland AE outbound sequence](./playbooks/ireland-ae-outbound-sequence.md), the [call block](./playbooks/call-block.md), the [claim register](./playbooks/CLAIM-REGISTER.md), and the privacy/terms drafts. |
| [`enablement/`](./enablement/) | Role guides ([AE](./enablement/roles/ae.md), [SDR](./enablement/roles/sdr.md), [CSM](./enablement/roles/csm.md)), a [30-60-90 ramp](./enablement/ramp/30-60-90.md), a [certification quiz](./enablement/certification/quiz.md) with sign-off and a live-drill rubric, and a [paste-anywhere](./enablement/PASTE-ANYWHERE.md) index. |
| [`integrations/`](./integrations/) | CRM clients for Salesforce and HubSpot, plus [`sequencer.py`](./integrations/sequencer.py), which turns the playbook into outbound tooling. |
| [`sequences/`](./sequences/) | The [30-day Ireland AE sequence](./sequences/ireland-ae-30day.yaml) consumed by the sequencer. |
| [`workflows/`](./workflows/) | Runnable workflow modules: [`crm_sync.py`](./workflows/crm_sync.py) and [`deal_stage_automation.py`](./workflows/deal_stage_automation.py). See [workflows/README.md](./workflows/README.md) for the multi-agent patterns these implement. |
| [`research-swarm/`](./research-swarm/README.md) | The swarm architecture doc, the agent prompts, and dated sample research outputs. |
| [`benchmarks/`](./benchmarks/README.md) | Experiment designs and runners (swarm size, framework comparison, model routing) and the objection-copilot manifest. **Status: designed, not run — there are no results.** |
| [`architectures/`](./architectures/README.md) | System designs as Mermaid: sales pipeline, compliance review, Hermes delegation, framework comparisons. |
| [`legal/`](./legal/README.md) | Counsel-facing artefacts: the Article 30 record, DPIA assessment, LIA template, breach and DSR procedures, processor transfer register, and the counsel decision log. All drafts. |
| [`docs/`](./docs/) | [Architecture](./docs/ARCHITECTURE.md), [Readiness and the 10/10 rubric](./docs/READINESS.md), [Troubleshooting and keyboard reference](./docs/TROUBLESHOOTING.md). |
| [`tests/`](./tests/) | The pytest suite: copilot routing, card content contracts, keyboard/UI behaviour, web auth and tenancy, privacy controls, CRM hardening, and the eval gates. |
| [`render.yaml`](./render.yaml) | The private Render web service and PostgreSQL blueprint. Ships with the copilot **disabled**. |
| [`CHANGELOG.md`](./CHANGELOG.md) | What changed and when, including superseded claims. |
| [`SECURITY.md`](./SECURITY.md) | Reporting process, secret rotation policy, log-content policy, and the supply-chain controls CI enforces. |
| [`ROLLOUT.md`](./ROLLOUT.md) | How the pilot is actually switched on, and which gates have to close first. |
| [`assets/`](./assets/) | Static brand and document assets. |
| [`AUTHOR.md`](./AUTHOR.md) | Author background and contact. |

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

The app is at `http://127.0.0.1:8080`.

### The counsel gate comes first

`OBJECTION_COPILOT_ENABLED` is `false` in `.env.example` **and** in `render.yaml`. Out of
the box `/readyz` reports `copilot_enabled: false` and returns 503, and the write path is refused. (`/healthz` is liveness only and stays 200 — that is by design, and it is why Render's health check points at it.) That is intentional: the
external pilot is counsel-gated. See [`docs/READINESS.md`](./docs/READINESS.md) for the
six gates, none of which this repository can close on its own.

To run the pilot **locally only**, set in `.env`:

```dotenv
PILOT_ACCESS_CODE=<a local invite code>
SESSION_SECRET=<python -c "import secrets; print(secrets.token_urlsafe(48))">
PILOT_EMAILS=you@example.com
OBJECTION_COPILOT_ENABLED=true
```

`DATABASE_URL` is optional. Without it, runs are held in memory for the life of the
process, which is what you want locally and not what you want in a pilot. `PILOT_RETENTION_DAYS`
(default 30) bounds retention either way.

### Environment variables

Every variable is documented inline in [`.env.example`](./.env.example). The ones the
Copilot uses:

| Variable | Required | Purpose |
|----------|----------|---------|
| `PILOT_ACCESS_CODE` | yes | The shared invite code for the pilot users. |
| `SESSION_SECRET` | yes | HMAC key for the session cookie. Use a long random value. |
| `PILOT_EMAILS` | recommended | Comma-separated allowlist. Empty disables the check — fine locally, wrong for a pilot. |
| `DATABASE_URL` | no | Postgres for `pilot_store`. Omit for in-memory. |
| `PILOT_RETENTION_DAYS` | no | Retention purge window. Default 30. **Raise above 35 before a pilot window opens** — the four-week window plus its seven-day verification is 35 days, and a day-1 event is purged at day 30 otherwise. |
| `PILOT_TRUSTED_PROXY_CIDRS` | behind a proxy | CIDRs of a proxy you control whose `X-Forwarded-For` is trusted for login rate limiting. Empty means the header is ignored. |
| `OBJECTION_COPILOT_ENABLED` | yes | Kill switch. `false` by default. |

The product path uses approved cards and **does not need an LLM key**. The offline
research swarm does:

```bash
export GROQ_API_KEY=...        # scouts
export GEMINI_API_KEY=...      # analysts, critics, evaluator
python -m orchestrator.run_swarm "your research prompt"
```

It fails loudly when the configured key is absent, rather than silently degrading.

### Keyboard reference

The whole flow is mouse-free. Single-key shortcuts are inert while you are typing in a
field; use <kbd>Tab</kbd> to leave one.

| Key | Action |
|-----|--------|
| <kbd>/</kbd> | Focus the objection input |
| <kbd>o</kbd> | Focus what the product does |
| <kbd>n</kbd> | Focus the desired next step |
| <kbd>c</kbd> | Focus the response format |
| <kbd>k</kbd> | Focus the category override |
| <kbd>Ctrl</kbd>+<kbd>Enter</kbd> | Prepare the response |
| <kbd>r</kbd> | Reload recent objections |
| <kbd>?</kbd> | Open the shortcut list |
| <kbd>Esc</kbd> | Close the dialog |

Every row is asserted in [`tests/test_keyboard_ui.py`](./tests/test_keyboard_ui.py) by
loading the real `web/app.js` into a DOM shim under Node and dispatching real key events.

### Checks

```bash
pytest                                    # full suite
mypy orchestrator                         # the CI type gate
ruff check .                              # full lint (the CI blocking gate is narrower)
node --check web/app.js                   # UI syntax
python .github/scripts/check_links.py     # relative Markdown links, no network
pip install build && python -m build --wheel   # confirm a non-editable install ships web/, orchestrator/evals/*.json and legal/*.json
```

## How the Copilot behaves

Stated plainly, because the details matter more than the feature list:

- **It routes, it does not generate.** Every response is one of 15 approved cards. There
  is no model call on this path.
- **It refuses rather than guesses.** No keyword evidence → HTTP 422 and a picker of all
  15 categories. Weak or ambiguous evidence → `needs_human_review` with a candidate list,
  **no card text, and no sources**. A tie never resolves to "the first one".
- **The score is not a probability.** `match_score` is a weighted hit count, labelled
  `score_is_calibrated: false` with the raw evidence spelled out. It is never rendered as
  a percentage.
- **The channel decides the artefact.** `spoken` makes the spoken script primary and
  hides the written block; `written` does the reverse; `both` makes the written follow-up
  primary and keeps the spoken script as the secondary block.
- **Every draft carries its pinpoint.** Two sources per card with article/annex
  locators, ELI permalinks, an as-of date, and a per-source `verified` / `unverified`
  state. `unverified` is shown, not hidden.
- **Quality is measured.** Sixteen checks run against the real card text and drive the
  result. A failing check blocks the draft and explains itself.
- **It never claims counsel approval.** `counsel_status` is `pending` on every card, and
  the advisory is surfaced in the response and the UI.

Details and rationale: [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md).

## Tools & Frameworks

**Runtime dependencies** (see `pyproject.toml`, mirrored in `requirements.txt`): `httpx`,
`aiohttp`, `pydantic`, `PyYAML`, `python-dotenv`, `asyncpg` (optional Postgres),
`defusedxml`. No JavaScript runtime is required to run the product; `node` is only used
by the UI test suite.

**Model providers** wired into `orchestrator/models.py` for the offline swarm: Groq,
Gemini, Anthropic, OpenRouter. None is used by the Copilot.

**Referenced in docs and architecture comparisons only:** LangGraph, CrewAI, AutoGen,
n8n, Hermes Agent.

## Status & Limits

This is a reference implementation with a private pilot surface. It is **not
production-ready**, and the following is true as of 2026-09-27:

- No external pilot has run. No deal-cycle, win-rate, or objection-resolution claim is
  made, because none has been measured.
- All 15 cards are `pending` counsel review. Nine amendment pinpoints are `unverified` and three are `contested`
  and are labelled as such in the product.
- The external gates — counsel approval, controller identity and lawful basis, published
  privacy notice and terms, the Article 30 record, the classifier evaluation gates, and
  human-subject outcome evidence — are **all open**. They are enumerated in
  [`docs/READINESS.md`](./docs/READINESS.md).
- Benchmarks are designed but not run. Architecture documents are designs, not results.
- The copilot is shipped disabled. `render.yaml` pins
  `OBJECTION_COPILOT_ENABLED=false`.

The claim inventory is [`playbooks/CLAIM-REGISTER.md`](./playbooks/CLAIM-REGISTER.md).
The privacy notice and pilot terms are
[`playbooks/PRIVACY-NOTICE-DRAFT.md`](./playbooks/PRIVACY-NOTICE-DRAFT.md) and
[`playbooks/PILOT-TERMS-DRAFT.md`](./playbooks/PILOT-TERMS-DRAFT.md); both remain
counsel-gated drafts. Report security issues per [`SECURITY.md`](./SECURITY.md).

## Built By

Built by [Ratin Sharma](./AUTHOR.md) — background, career numbers, and contact live in
[AUTHOR.md](./AUTHOR.md). The career numbers are author-reported.

## License

[MIT](./LICENSE) — use it, fork it, build on it. Please don't claim you wrote the
playbooks.

If any of this is useful to you, fork it and adapt it — PRs with corrections or new
playbooks are welcome. See [`CONTRIBUTING.md`](./CONTRIBUTING.md).
