# Contributing to Agentic GTM

This repo is built by a working AE who ships agentic workflows in production. Contributions are welcome but quality bar is high.

## What We Accept

1. **New playbooks** — Must include: real scenario, agent architecture, prompts, and measurable outcome (or expected outcome if new). Structure must follow the playbook template in [playbooks/_TEMPLATE.md](playbooks/_TEMPLATE.md) (canonical structure for all files under `playbooks/`).
2. **New workflow patterns** — Must be runnable or reproducible with clear setup instructions.
3. **Research swarm improvements** — Better prompts, new scout sources, improved evaluation criteria.
4. **Benchmarks** — Must include methodology, raw data, and reproducible setup.
5. **Diagrams & architectures** — Must be clear, accurate, and use Mermaid or exported images.

## What We Don't Accept

- Framework tutorials (those belong in framework docs, not here)
- Theoretical "what if" content without runnable code
- Pure link dumps
- Playbooks that don't follow the [playbooks/_TEMPLATE.md](playbooks/_TEMPLATE.md) structure (missing scenario, architecture, prompts, or outcome sections)
- Anything without a GTM or commercial translation

## How to Contribute

1. Fork the repo
2. Create a branch: `git checkout -b feature/your-feature-name`
3. Make your changes following the structure above
4. Submit a PR with:
   - What you added
   - Why it's better than existing alternatives
   - How you tested it
5. Reviews: playbook changes (new or edited files under `playbooks/`) require **two approvals** before merge — a **content reviewer** (structure against [playbooks/_TEMPLATE.md](playbooks/_TEMPLATE.md), prompts, style guide) and a **domain reviewer** (GTM/regulatory accuracy — e.g. GDPR or EU AI Act claims). Both must sign off independently; one approval is not sufficient for playbook changes. Other contributions need one approval. Reviews typically turn around within a few business days.

## Style Guide

- Markdown for all docs
- Mermaid for diagrams (inline in MD)
- Python for any runnable code (with requirements.txt)
- All prompts in fenced code blocks
- Metrics/outcomes in tables
- No emojis except flag/country markers in playbook titles (and where already established)
- Terminology consistency: use **"multi-agent swarm"** for the agent patterns in this repo — don't alternate with "agent team", "AI agents system", etc.
- MEDDPICC is always all caps (never "Meddpicc" or "MEDDPICC" mixed case)

## Questions?

Open an issue or reach out on [LinkedIn](https://linkedin.com/in/ratin-sharma-ae).
