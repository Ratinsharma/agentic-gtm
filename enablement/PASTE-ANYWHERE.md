# Paste-Anywhere: Using the Swarm Prompts Without Code

No Python, no orchestrator, no API keys — every swarm prompt in this repo is plain text you can run by hand in ChatGPT, Claude, Gemini, or any chat UI.

## The 4-step loop

1. **Copy one prompt block** from [`../research-swarm/prompts/scout-agents.md`](../research-swarm/prompts/scout-agents.md) or [`../research-swarm/prompts/analyst-critic-prompts.md`](../research-swarm/prompts/analyst-critic-prompts.md).
2. **Paste it as your first message** in a fresh conversation — it acts as the system/role prompt.
3. **Send your research topic as the second message**, e.g. `Research: multi-agent frameworks for sales enablement`.
4. **Copy the output and paste it forward** — it becomes the input to the next wave's prompt in a new conversation. Chain wave-by-wave until the Evaluator signs off.

## Roles usable today

Every prompt in the directory works in a chat UI today — including roles the Python orchestrator doesn't run yet (marked *planned* in [`../research-swarm/prompts/README.md`](../research-swarm/prompts/README.md)).

| Wave | Role(s) | Prompt file | Input | Output |
|------|---------|-------------|-------|--------|
| 1 | GitHub, arXiv, Product Hunt, Company Blog, X/Twitter\*, LinkedIn\* Scouts | [scout-agents.md](../research-swarm/prompts/scout-agents.md) | Your research topic | Ranked list of repos/papers/posts, each with a strength + weakness assessment |
| 2 | Pattern, Adoption\*, Gap Analysts | [analyst-critic-prompts.md](../research-swarm/prompts/analyst-critic-prompts.md) | All Wave 1 outputs | Emerging patterns, traction verdicts, white-space map |
| 3 | Quality, Commercial, Compliance\* Critics | [analyst-critic-prompts.md](../research-swarm/prompts/analyst-critic-prompts.md) | Wave 2 outputs | 1–5 scored critiques, flags for toy/weak/non-compliant options |
| 4 | Synthesizer | [analyst-critic-prompts.md](../research-swarm/prompts/analyst-critic-prompts.md) | All prior outputs | One designed superior solution (spec + architecture + differentiation) |
| 5 | GTM Translator | [analyst-critic-prompts.md](../research-swarm/prompts/analyst-critic-prompts.md) | Wave 4 solution | Sales-ready playbook with objection handling and talk tracks |
| 6 | Evaluator | [analyst-critic-prompts.md](../research-swarm/prompts/analyst-critic-prompts.md) | Wave 5 playbook | Pass/fail quality gate + required fixes before publishing |

\* *Planned role — prompt exists, not wired into the orchestrator.*

## Practical rules

- **One role per conversation.** Don't mix scouts and critics in the same thread — each prompt assumes a fresh context.
- **Feed forward verbatim.** Paste the full previous wave's output, not your summary of it — the next prompt's locked output structure depends on the raw input.
- **Re-anchor drifted output.** If the model wanders, ask it to follow the exact output format named at the bottom of the prompt.
- **Parallelize by hand.** Run all Wave 1 scouts in separate chat tabs simultaneously, then batch their outputs into each Wave 2 analyst.
- **Playbook-specific work.** The EU AI Act objection playbook applies these same roles tuned to regulatory monitoring — see [`../playbooks/eu-ai-act-objection-playbook/README.md`](../playbooks/eu-ai-act-objection-playbook/README.md).

Full prompt index and code-based usage (Claude API, n8n, Hermes): [`../research-swarm/prompts/README.md`](../research-swarm/prompts/README.md)
