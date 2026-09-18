# Agentic GTM

Production-grade multi-agent workflows for sales, GTM, and AI compliance — built by an AE who closes deals. Flagship: EU AI Act Sales Objection Playbook + multi-agent research swarm.

> Docs-and-playbook toolkit (Markdown). References Hermes, Claude, LangGraph, CrewAI, and n8n; not a runnable app package.

## Features

- **EU AI Act Sales Objection Playbook** — compliance-aware AE objection handling
- **Research swarm** — scout → analyze → critique → synthesize → GTM translate → evaluate → distribute
- **Workflow patterns** — research, debate, pipeline, hierarchical, router, quality-gate swarms
- **Architectures** — Mermaid/system designs for Hermes + Claude / n8n pipelines
- **Benchmarks** — notes on swarm size vs quality/cost/latency
- Sample research outputs under `research-swarm/output/`

## Stack

- Markdown playbooks and prompts (primary artifact)
- Referenced orchestration: Hermes Agent, Claude / Anthropic API, LangGraph, CrewAI, n8n
- Diagrams: Mermaid

## Quickstart

```bash
git clone https://github.com/Ratinsharma/agentic-gtm.git
cd agentic-gtm
```

1. Read the [EU AI Act Sales Objection Playbook](./playbooks/eu-ai-act-objection-playbook/README.md)
2. Follow [research-swarm/README.md](./research-swarm/README.md) for swarm prompts and outputs
3. Browse [workflows/README.md](./workflows/README.md) for reusable multi-agent patterns

There is no root `package.json` — this repo is documentation and playbook content.

## Structure

```
playbooks/          # Sales playbooks (EU AI Act flagship)
research-swarm/     # Swarm architecture, prompts, dated outputs
workflows/          # Multi-agent pattern catalog
architectures/      # System designs and diagrams
benchmarks/         # Experiments and metrics notes
CONTRIBUTING.md
LICENSE
```

## Notes

- Repository is **private** while content is written in an open-source / shareable style.
- Do not invent a code entrypoint; contribute docs, playbooks, and prompts.

## License

MIT — see [LICENSE](./LICENSE).

## Author

**Ratin Sharma** (Dublin) — Senior AE / AI Agent Architect  
LinkedIn: [linkedin.com/in/ratin-sharma-ae](https://linkedin.com/in/ratin-sharma-ae) · [GitHub](https://github.com/Ratinsharma)

## Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md).