# agentic-gtm

A buyer-facing sentence is blocked unless an approved claim or a human-confirmed quote covers it. A human sends. This repository has no send function.

![Walkthrough: a blocked claim, an ignored injection, and a draft waiting for a human.](assets/demo.gif)

## Install

```bash
pip install -e ".[dev]"
agentic-gtm doctor
agentic-gtm agent draft --account harbourline-logistics --writer scripted-naive
```

## Your company

`init` creates an empty pack. `import` only proposes sentences. `approve` accepts one claim at a time.

```bash
agentic-gtm init --workspace ./co --name acme --product Acme
agentic-gtm import --workspace ./co --name acme --from ./notes.md
agentic-gtm approve --workspace ./co --name acme --id ACME-001 --owner you --expires 2027-12-31 --source-url file:./notes.md
```

## One run, then a person

```bash
agentic-gtm work --store gtm.db --account harbourline-logistics --pack fieldstone-demo
agentic-gtm decide --store gtm.db --run RUN --action approve
agentic-gtm morning --book book.json --today 2026-12-29 --pages pages.json --product Fieldstone
```

`morning` reads local snapshots. It does not fetch. A quiet day prints nothing.

## Two-minute demo

```bash
py -3 scripts/demo_two_minutes.py
```

No API key. The script prints `nothing was sent`.

## What was measured

Numbers: [`evals/section4.json`](evals/section4.json). Shipping default is rules only (false-pass 0/178 on the dev pack, false-block 100/102). A local model is optional and is not the default. The sealed holdout, the clean-machine clock, and the injection behaviour-change rate are not measured. Limits: [docs/LIMITS.md](docs/LIMITS.md).

The objection copilot returns one of 15 cards or refuses. Counsel status is pending. Not legal advice.

```bash
agentic-gtm ask "How do we know this AI system is not high-risk?"
```

On 120 synthetic paraphrases the router gave 0 wrong cards (1 direct, 26 clarify, 93 refuse). Source `benchmarks/objection-copilot/heldout_paraphrases.v1.results.json`. Unreviewed.

```mermaid
flowchart LR
  pages[Pages] --> researcher[Researcher]
  researcher --> writer[Writer]
  writer --> firewall[Firewall]
  firewall -->|shippable| queue[Approval queue]
  queue --> human[Human sends]
  firewall -->|blocked| writer
```

## Also in this repo

Personal project by Ratin Sharma. No company, customers, or service.

- [Claim Firewall](docs/CLAIM-FIREWALL.md), [limits](docs/LIMITS.md), [agent loop](docs/AGENT.md), [tracing](docs/OTEL.md).
- [MCP](docs/MCP.md). Skills: [evidence or silence](skills/evidence-or-silence/SKILL.md), [EU AI Act objection](skills/eu-ai-act-objection/SKILL.md).
- The human copies `outbox/<id>.md`. Nothing here sends mail.

[![CI](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/ci.yml/badge.svg)](https://github.com/Ratinsharma/agentic-gtm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)
