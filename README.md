# Agentic GTM

[![CI](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/ci.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/ci.yml)
[![Links](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/links.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/links.yml)
[![Security](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/security.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)

> An EU AI Act Objection Copilot for AEs: 15 versioned objection cards, a keyboard-first
> pilot web app, and the offline research swarm that keeps the playbooks current.
> It routes, it does not generate: every draft is one of the 15 approved cards, and a
> weak match is refused rather than guessed. Sales enablement only — not legal advice,
> and not a classification tool.

## Start here

| If you want to… | Go to |
|-----------------|-------|
| Run the pilot app locally | [Quick Start](#quick-start) below |
| Understand how it works | [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) |
| Know what is **not** ready | [`docs/READINESS.md`](./docs/READINESS.md) |
| Fix something that broke | [`docs/TROUBLESHOOTING.md`](./docs/TROUBLESHOOTING.md) |
| Check the claims | [`playbooks/CLAIM-REGISTER.md`](./playbooks/CLAIM-REGISTER.md) |
| Contribute | [`CONTRIBUTING.md`](./CONTRIBUTING.md) |

## What this is — and is not

**Is:** a deterministic objection copilot. It routes an AE's objection to one of 15
approved cards (each with spoken script, written follow-up, two pinpointed sources with
verified/unverified state and `pending` counsel status), offers a 15-category picker when
evidence is absent (HTTP 422), asks for a choice when a tie is ambiguous, and labels its
match score as an uncalibrated ranking signal — never a probability.

**Is not:** an agent, a generator, or a measured product. No LLM call exists on the
product path. No pilot has run; every card is `pending` counsel review; benchmarks are
designed, not run. The detailed inventory of what every number does and does not mean
is [`docs/READINESS.md`](./docs/READINESS.md), and every claim is registered in
[`playbooks/CLAIM-REGISTER.md`](./playbooks/CLAIM-REGISTER.md).

Outside the copilot, this repo also holds the offline research swarm
(`orchestrator/run_swarm.py`, Groq/Gemini/Anthropic/OpenRouter), CRM integrations,
outbound sequences, and enablement material for AE/SDR/CSM roles. Those are designs and
templates, not measured results.

## Quick Start

Requires Python 3.10+. `node` is only needed for the UI test suite, not the app.

```bash
git clone https://github.com/Ratinsharma/agentic-gtm.git
cd agentic-gtm

python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate

pip install -e ".[dev]"
# or, with uv (no lockfile in this repo):
#   uv venv
#   uv pip install -e ".[dev]"
cp .env.example .env  # macOS/Linux; Windows PowerShell: Copy-Item .env.example .env

pytest
agentic-gtm-copilot
```

The app is at `http://127.0.0.1:8080`.

### The counsel gate comes first

`OBJECTION_COPILOT_ENABLED` is `false` in `.env.example`. Out of
the box `/readyz` reports `copilot_enabled: false` and returns 503, and the write path is
refused. (`/healthz` is liveness only and stays 200 — that is by design.) This repository
has no deploy manifest. That is intentional: the external pilot is
counsel-gated. See [`docs/READINESS.md`](./docs/READINESS.md) for the six gates, none of
which this repository can close on its own.

The counsel gate also runs **on the serving path**: if the flag is on but any card or
source pin claims `approved` without a backing `Decided` row in
[`legal/COUNSEL-DECISION-LOG.md`](./legal/COUNSEL-DECISION-LOG.md), drafts are refused
with reason `counsel_gate_failed` until the process is restarted.

To run the pilot **locally only**, set in `.env`:

```dotenv
PILOT_ACCESS_CODE=<a local invite code>
SESSION_SECRET=<python -c "import secrets; print(secrets.token_urlsafe(48))">
PILOT_EMAILS=you@example.com
OBJECTION_COPILOT_ENABLED=true
```

`DATABASE_URL` is optional. Without it, runs are held in memory for the life of the
process — fine locally, wrong for a pilot. `PILOT_RETENTION_DAYS` (default 30; raise
above 35 before a pilot window opens) bounds retention either way. Every variable is
documented inline in [`.env.example`](./.env.example).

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
ruff check .                              # full lint
node --check web/app.js                   # UI syntax
python .github/scripts/check_links.py     # relative Markdown links, no network
```

## Built By

[Ratin Sharma](./AUTHOR.md) — Senior AE. Background and contact in
[AUTHOR.md](./AUTHOR.md); the career numbers there are author-reported.

## License

[MIT](./LICENSE) — use it, fork it, build on it. Please don't claim you wrote the
playbooks. PRs with corrections or new playbooks are welcome; see
[`CONTRIBUTING.md`](./CONTRIBUTING.md).
