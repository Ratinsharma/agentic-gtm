# agentic-gtm

Evidence or silence: a guardrailed BDR agent. Every claim it makes to a buyer cites an approved source or a verbatim quote — or it is blocked. A human sends.

![Walkthrough: a blocked claim, an ignored injection, and a draft waiting for a human.](assets/demo.gif)

- **Claim Firewall with receipts.** A sentence is blocked unless an approved claim or a verbatim quote covers it. The receipt names the source.
- **Prompt-injection guard measured in an eval.** Hits in untrusted pages are excluded from evidence and logged. The harness is `evals/firewall/`. No results file is committed yet.
- **Deterministic EU AI Act objection copilot that cites or refuses.** It returns one of 15 cards or it refuses. Counsel status is pending. Not legal advice.

```bash
pip install -e ".[dev]"
# or: uv venv && uv pip install -e ".[dev]"
agentic-gtm agent draft --account harbourline-logistics --writer scripted-naive
agentic-gtm ask "How do we know this AI system is not high-risk?"
agentic-gtm-copilot --demo
```

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/Ratinsharma/agentic-gtm)
```bash
claude mcp add agentic-gtm -- agentic-gtm-mcp
```

```mermaid
flowchart LR
  pages[Pages] --> researcher[Researcher]
  researcher --> writer[Writer]
  writer --> firewall[Firewall]
  firewall -->|shippable| queue[Approval queue]
  queue --> human[Human sends]
  firewall -->|blocked| writer
```

| What | Result |
| --- | --- |
| Firewall eval (unsupported claims per 100 drafts, and how many the firewall stops) | Not yet run |
| Held-out objection router | top-1 1 of 120 (0.0083); clarify 26 of 120 (0.2167); clarify-gold-category 0 of 120 (0.0000); wrong-card 0; refusal on negatives 24 of 24 (1.0000). Synthetic, authored by a coding agent, unreviewed. Source `benchmarks/objection-copilot/heldout_paraphrases.v1.results.json`. |

On 120 messy synthetic paraphrases (authored by a coding agent, unreviewed) the deterministic router gave 0 wrong cards. It answered 1 directly, asked to clarify 26, and refused 93. It fails safe; coverage is the job of the LLM normalizer at the edge, whose eval is key-gated and not yet run. This is a design trade-off, not a success or a failure.

## Also in this repo

Personal portfolio project by Ratin Sharma. No company, customers or service.

Limits, and the entailment rates with the model on and off: [docs/LIMITS.md](docs/LIMITS.md).

```bash
py -3 scripts/demo_two_minutes.py
agentic-gtm init --workspace ./co --name acme --product Acme
agentic-gtm work --store gtm.db --account harbourline-logistics --pack fieldstone-demo
agentic-gtm morning --book book.json --today 2026-12-29 --pages pages.json --product Fieldstone
```

No API key. The demo prints `nothing was sent`. `morning` reads local files. It does not fetch.

- [A BDR week](docs/BDR-WEEK.md) maps the repo onto Monday–Friday. No results are claimed there.
- [MCP server and Claude Skills](docs/MCP.md). Skills: [evidence or silence](skills/evidence-or-silence/SKILL.md) and [EU AI Act objection](skills/eu-ai-act-objection/SKILL.md).
- Research swarm: [`orchestrator/run_swarm.py`](orchestrator/run_swarm.py) and [`research-swarm/README.md`](research-swarm/README.md).
- CRM sync: [`workflows/crm_sync.py`](workflows/crm_sync.py). The agent does not write to a CRM.
- Legal templates, not in use: [pilot terms](templates/legal/PILOT-TERMS-DRAFT.md) and [privacy notice](templates/legal/PRIVACY-NOTICE-DRAFT.md).
- Trace viewer: [`site/index.html`](site/index.html). Serve the `site/` directory over HTTP. There is no deploy workflow in this repository.
- [Agent loop](docs/AGENT.md), [Claim Firewall](docs/CLAIM-FIREWALL.md), [firewall eval](docs/EVAL-FIREWALL.md), [tracing](docs/OTEL.md).
- Local entailment is on by default. One setup command: `pip install -e ".[nli]" && python -c "from huggingface_hub import snapshot_download; snapshot_download('cross-encoder/nli-deberta-v3-xsmall', revision='a150876415327c80daeff35ca6f68f5ed8cf5c24')"`
- Objection copilot readiness, including the counsel gate: [`docs/READINESS.md`](docs/READINESS.md).

The human copies `outbox/<id>.md`. This repository does not send email.

[![CI](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/ci.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/ci.yml)
[![Links](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/links.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/links.yml)
[![Security](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/security.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)
