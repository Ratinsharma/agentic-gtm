# Multi-Agent Workflow Patterns

Production-tested patterns for multi-agent systems applied to GTM/sales problems.

> **Scope note.** The **Objection Copilot** — the product in this repository — is
> deliberately *not* one of these patterns. It is a deterministic, card-backed routing
> service with no LLM call on the request path. See
> [`../docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md) for why. The patterns below are
> how the offline research swarm and the benchmark harness are built, and they are the
> right tool when the task is genuinely open-ended research rather than drafting from an
> approved card.

## Pattern Categories

### 1. Research Swarm (Parallel Scouts → Analysis → Synthesis)
The flagship pattern powering this repo. Full documentation: [../research-swarm/README.md](../research-swarm/README.md)

**Best for:** Market research, competitive analysis, landscape mapping
**Agents:** 5-18 (scales with breadth needed)
**Cost:** ~$0.05-0.15 per run (with Groq/Gemini for scouts, Claude/GPT for synthesis)

### 2. Debate Swarm (Position → Counterposition → Resolution)
Two agents argue opposing positions. A third agent judges and synthesizes the best answer.

**Best for:** Objection handling prep, competitive positioning
**Agents:** 3 (Position A, Position B, Judge)
**Cost:** ~$0.01-0.03 per run

```mermaid
graph LR
    A[Position Agent] --> J[Judge Agent]
    B[Counterposition Agent] --> J
    J --> S[Resolution]
```

> In production the shipped version of objection prep is **not** a debate swarm. It is
> the deterministic card router in
> [`../orchestrator/objection_copilot/`](../orchestrator/objection_copilot/), because an
> AE needs a reviewable draft with a citable pinpoint, not a synthesised opinion. Use a
> debate swarm to *research and improve* the cards; do not put one on the live path.

### 3. Pipeline Swarm (Sequential Processing)
Agents process in sequence, each handling one transformation step.

**Best for:** Lead → Qualify → Enrich → Score → Outreach
**Agents:** 4-6
**Cost:** ~$0.01-0.05 per prospect

```mermaid
graph LR
    A[Lead Capture] --> B[Qualification Agent]
    B --> C[Enrichment Agent]
    C --> D[Scoring Agent]
    D --> E[Outreach Agent]
```

### 4. Hierarchical Swarm (Orchestrator → Workers → Aggregator)
One orchestrator delegates to workers, then aggregates results. Used by Hermes Agent internally.

**Best for:** Complex multi-step tasks with parallelizable sub-tasks
**Agents:** 1 + N workers
**Cost:** varies by worker count

```mermaid
graph TD
    O[Orchestrator] --> W1[Worker 1]
    O --> W2[Worker 2]
    O --> W3[Worker 3]
    O --> W4[Worker 4]
    W1 --> A[Aggregator]
    W2 --> A
    W3 --> A
    W4 --> A
```

### 5. Router Swarm (Classifier → Specialized Agents)
A classifier agent routes each input to the right specialist agent.

**Best for:** Handling mixed inbox/leads (inbound, outbound, support, etc.)
**Agents:** 1 classifier + N specialists
**Cost:** ~$0.001-0.01 per routed item

```mermaid
graph TD
    I[Input] --> C[Classifier]
    C -->|high-value| A1[Enterprise AE Agent]
    C -->|mid-market| A2[Commercial AE Agent]
    C -->|SMB| A3[ISB AE Agent]
    C -->|support| A4[CS Agent]
```

### 6. Quality Gate Swarm (Producer → Critics → Publisher)
One agent produces content. Multiple critics evaluate different aspects. Publisher releases if all gates pass.

**Best for:** Content generation (playbooks, outreach, proposals)
**Agents:** 1 producer + N critics + 1 publisher
**Cost:** ~$0.02-0.05 per output

```mermaid
graph TD
    P[Producer] --> Q1[Quality Critic]
    P --> Q2[Compliance Critic]
    P --> Q3[Commercial Critic]
    Q1 --> Pub[Publisher]
    Q2 --> Pub
    Q3 --> Pub
    Pub -->|all pass| R[Published]
    Pub -->|any fail| P
```

---

## Framework Comparison (Quick Reference)

| Framework | Best For | Complexity | Cost | Multi-Paradigm |
|-----------|----------|-----------|------|----------------|
| Hermes Agent | General orchestration, delegation | Medium | Low (uses any API) | Yes |
| Claude Code | Coding-focused agents | Low | Claude API only | Limited |
| LangGraph | Complex stateful graphs | High | Any LLM | Yes |
| CrewAI | Role-based delegation | Medium | Any LLM | Yes |
| AutoGen | Conversational agents | High | Any LLM | Yes |
| n8n | Visual workflow automation | Low-Medium | No LLM cost (API calls) | Limited |

Runnable framework examples are on the roadmap (see [benchmarks/README.md](../benchmarks/README.md) for the planned comparison experiments). Runnable utility scripts already live in this directory — see below.

## Runnable Scripts in This Directory

| Script | Purpose | Notes |
|--------|---------|-------|
| [deal_stage_automation.py](deal_stage_automation.py) | Automated deal stage transitions based on signals | Signal/trigger rules map stages from identified → closed_won/closed_lost; reads `*.json` deal fixtures from a configurable data dir |
| [crm_sync.py](crm_sync.py) | CRM integration — bi-directional sync patterns | Salesforce and HubSpot field/stage mappings; falls back to offline CSV export and raises `CRMConfigError` naming any missing credential |

The CRM clients themselves live in [`../integrations/`](../integrations/), along with
[sequencer.py](../integrations/sequencer.py), which turns the playbook into outbound
tooling using the sequence in [`../sequences/`](../sequences/).
