# Agent Prompts Index

This directory contains system prompts for every agent role in the research swarm. Some roles have prompts but are not yet wired into the Python orchestrator (`orchestrator/run_swarm.py`) — those are marked **planned** below.

## Scout Agents (Wave 1 — Parallel)
Run scouts simultaneously. Each scans a different source.
- [`scout-agents.md`](./scout-agents.md) — 6 scout agent prompts:
  - GitHub Scout *(implemented)*
  - arXiv Scout *(implemented)*
  - X/Twitter Scout *(planned — prompt exists, not wired into the orchestrator)*
  - Product Hunt Scout *(implemented)*
  - Company Blog Scout *(implemented)*
  - LinkedIn Scout *(planned — prompt exists, not wired into the orchestrator)*

## Analysts (Wave 2 — Parallel, after scouts)
Run analysts simultaneously on scout outputs.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — includes:
  - Pattern Analyst (what patterns are emerging) *(implemented)*
  - Adoption Analyst (what has real traction) *(planned)*
  - Gap Analyst (where the white space is) *(implemented)*

## Critics (Wave 3 — Parallel, after analysts)
Run critics simultaneously on analyst outputs.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — includes:
  - Quality Critic (production-ready or toy?) *(implemented)*
  - Commercial Critic (does this drive revenue?) *(implemented)*
  - Compliance Critic (does this handle regulation?) *(planned)*

## Synthesizer (Wave 4 — After critics)
Single agent that takes all prior outputs and designs superior solutions.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — Synthesizer prompt

## GTM Translator (Wave 5 — After synthesizer)
Single agent that converts technical solutions into sales playbooks.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — GTM Translator prompt

## Evaluator (Wave 6 — After GTM translator)
Single agent that quality-gates every output before publishing.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — Evaluator prompt

## EU AI Act Playbook Prompts
The objection playbook applies these same swarm roles, tuned to EU AI Act monitoring — see its ["Swarm Agent Prompts" section](../../playbooks/eu-ai-act-objection-playbook/README.md), which links back here as the single source.

---

## Paste-anywhere (no Python required)

Every prompt in this directory is plain text — you don't need the orchestrator to use it. Full walkthrough with per-wave inputs/outputs: [`../../enablement/PASTE-ANYWHERE.md`](../../enablement/PASTE-ANYWHERE.md).

1. Open the prompt file (e.g. [`scout-agents.md`](./scout-agents.md)) and copy one prompt block.
2. Paste it into ChatGPT, Claude, or any chat UI as your first message (it acts as the system/role prompt).
3. Send your research topic as a second message, e.g. `Research: multi-agent frameworks for sales enablement`.
4. Copy the output and paste it into the next wave's prompt (scout output → Pattern Analyst → Quality Critic → Synthesizer → GTM Translator → Evaluator), chaining waves by hand.

Tips:
- One role per conversation — don't mix scouts and critics in the same thread.
- Ask for the exact output format named at the bottom of each prompt if the model drifts.
- Planned roles (X/Twitter, LinkedIn, Adoption, Compliance) work fine this way even though the Python orchestrator doesn't run them yet.

---

## Usage

Each prompt is designed to be:
1. **Model-agnostic** — works with any LLM (Claude, GPT, Gemini, Groq, local models)
2. **Self-contained** — the agent doesn't need external context beyond its inputs
3. **Structured output** — each prompt specifies exact output format
4. **Composable** — outputs from one agent are designed to be inputs to the next

## Implementation

### In Hermes Agent
```python
# Wave 1: Scouts (parallel via delegate_task)
scouts = delegate_task(tasks=[
    {"goal": "Run GitHub Scout prompt...", "role": "leaf"},
    {"goal": "Run arXiv Scout prompt...", "role": "leaf"},
    {"goal": "Run X/Twitter Scout prompt...", "role": "leaf"},
    {"goal": "Run Product Hunt Scout prompt...", "role": "leaf"},
    {"goal": "Run Blog Scout prompt...", "role": "leaf"},
    {"goal": "Run LinkedIn Scout prompt...", "role": "leaf"},
])

# Wave 2: Analysts (parallel, after scouts return)
analysts = delegate_task(tasks=[
    {"goal": "Run Pattern Analyst on: " + scout_results, "role": "leaf"},
    {"goal": "Run Adoption Analyst on: " + scout_results, "role": "leaf"},
    {"goal": "Run Gap Analyst on: " + scout_results, "role": "leaf"},
])

# ... continue through waves 3-7
```

### In Claude API (direct)
```python
import anthropic

client = anthropic.Anthropic()

# Each agent = one API call with the system prompt
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    system=SCOUT_AGENT_PROMPT,
    messages=[{"role": "user", "content": research_query}]
)
```

### In n8n
Each agent = one HTTP Request node pointing to your LLM API of choice, with the system prompt configured in the node.

---

## Prompt Design Principles

1. **Role clarity** — Each prompt starts with "You are a [specific role] in a multi-agent research swarm"
2. **Explicit instructions** — No vague "analyze this"
3. **Structure locked** — Output format is specified in the prompt
4. **Action-oriented** — Every prompt asks for specific, actionable output
5. **Chainable** — Outputs are designed to feed into the next wave's inputs
