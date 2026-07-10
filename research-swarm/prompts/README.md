# Agent Prompts Index

This directory contains production-ready system prompts for every agent role in the research swarm.

## Scout Agents (Wave 1 — Parallel)
Run 6+ scouts simultaneously. Each scans a different source.
- [`scout-agents.md`](./scout-agents.md) — 6 scout agent prompts:
  - GitHub Scout
  - arXiv Scout
  - X/Twitter Scout
  - Product Hunt Scout
  - Company Blog Scout
  - LinkedIn Scout

## Analysts (Wave 2 — Parallel, after scouts)
Run 3 analysts simultaneously on scout outputs.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — includes:
  - Pattern Analyst (what patterns are emerging)
  - Adoption Analyst (what has real traction)
  - Gap Analyst (where the white space is)

## Critics (Wave 3 — Parallel, after analysts)
Run 3 critics simultaneously on analyst outputs.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — includes:
  - Quality Critic (production-ready or toy?)
  - Commercial Critic (does this drive revenue?)
  - Compliance Critic (does this handle regulation?)

## Synthesizer (Wave 4 — After critics)
Single agent that takes all prior outputs and designs superior solutions.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — Synthesizer prompt

## GTM Translator (Wave 5 — After synthesizer)
Single agent that converts technical solutions into sales playbooks.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — GTM Translator prompt

## Evaluator (Wave 6 — After GTM translator)
Single agent that quality-gates every output before publishing.
- [`analyst-critic-prompts.md`](./analyst-critic-prompts.md) — Evaluator prompt

## EU AI Act Playbook-Specific Prompts
The objection playbook has dedicated scout and maintainer prompts:
- [`../playbooks/eu-ai-act-objection-playbook/README.md`](../playbooks/eu-ai-act-objection-playbook/README.md) — see "Swarm Agent Prompts" section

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
