# The Multi-Agent Research Swarm

> **How every asset in this repo gets researched, validated, and built.**

This document describes the flagship multi-agent research workflow that powers `agentic-gtm`. It's both a working system and a public demonstration of production-grade multi-agent orchestration applied to GTM problems.

---

## Architecture Overview

```mermaid
graph TD
    A[Orchestrator] --> B[Scout Agents]
    A --> C[Analyst Agents]
    A --> D[Critic Agents]
    
    B --> B1[GitHub Scout]
    B --> B2[arXiv Scout]
    B --> B3[X/Twitter Scout]
    B --> B4[Product Hunt Scout]
    B --> B5[Company Blog Scout]
    
    C --> C1[Pattern Analyst]
    C --> C2[Adoption Analyst]
    C --> C3[Gap Analyst]
    
    D --> D1[Quality Critic]
    D --> D2[Commercial Critic]
    D --> D3[Compliance Critic]
    
    C --> E[Synthesizer Agents]
    D --> E
    
    E --> F[GTM Translator]
    F --> G[Evaluator]
    G --> H[Distribution Agents]
    H --> H1[Markdown]
    H --> H2[LinkedIn Thread]
    H --> H3[Notion Template]
    H --> H4[Diagram]
```

## Agent Roles

### Layer 1: Scouts (Parallel)
Each scout agent runs independently and simultaneously, sweeping a different source for relevant material.

| Agent | Source | Target |
|-------|--------|--------|
| GitHub Scout | GitHub trending, search | Repos with 100+ stars related to AI agents, sales automation, GTM |
| arXiv Scout | arxiv.org | Papers on multi-agent systems, LLM orchestration, agent benchmarks |
| X/Twitter Scout | X search | Viral threads about AI agents for sales, GTM workflows |
| Product Hunt Scout | Product Hunt | New AI agent tools launching, especially sales/GTM focused |
| Blog Scout | Company engineering blogs | How Anthropic, OpenAI, LangChain, etc. recommend building agents |
| LinkedIn Scout | LinkedIn posts | High-engagement content about AI in sales |

### Layer 2: Analysts (Parallel, After Scouts)
Analysts process scout outputs in parallel.

| Agent | Function |
|-------|----------|
| Pattern Analyst | Identifies recurring patterns across findings (what everyone is doing) |
| Adoption Analyst | Gauges real adoption/traction (stars, forks, mentions, user counts) |
| Gap Analyst | Identifies what's missing — especially GTM-specific, compliance, and commercial translation gaps |

### Layer 3: Critics (Parallel, After Analysts)
Critics ruthlessly evaluate existing solutions.

| Agent | Function |
|-------|----------|
| Quality Critic | Is the code/workflow actually good? Production-ready or toy? |
| Commercial Critic | Does this translate to revenue? Would a real AE use this? |
| Compliance Critic | Does this handle regulatory concerns (EU AI Act, GDPR, etc.)? |

### Layer 4: Synthesizer (After Critics)
Takes analyst + critic outputs and designs superior versions.

### Layer 5: GTM Translator (After Synthesis)
Converts technical designs into:
- Sales playbooks (MEDDPicc-integrated)
- Objection handling scripts
- Pipeline automation workflows
- Compliance-aware selling guides

### Layer 6: Evaluator (After GTM Translation)
Scores each output on:
- Actionability (1-5): Can someone use this today?
- Differentiation (1-5): Is this better than what exists?
- Credibility (1-5): Does this demonstrate real expertise?
- Engagement potential (1-5): Will this drive LinkedIn/SSH/inbound?
- Commercial impact (1-5): Does this connect to revenue?

Minimum threshold: 4/5 average to publish.

### Layer 7: Distribution (After Evaluation)
Formats the approved content for:
- Markdown (repo)
- LinkedIn thread
- Notion template structure
- Diagram generation
- Video script

---

## Orchestration Pattern

```
Wave 1: All scouts fire in parallel (6 agents)
  → Wait for all
Wave 2: All analysts process in parallel (3 agents)
  → Wait for all
Wave 3: All critics evaluate in parallel (3 agents)
  → Wait for all
Wave 4: Synthesizer runs (1 agent, takes all prior outputs)
Wave 5: GTM Translator runs (1 agent)
Wave 6: Evaluator runs (1 agent)
  → If score < 4/5: Loop back to Wave 4 with critic feedback
  → If score >= 4/5: Proceed
Wave 7: Distribution agents fire in parallel (4 agents)
  → Publish
```

## Implementation

### Option A: Hermes Agent (Primary)
- Uses `delegate_task` for parallel agents
- Each wave dispatched as a batch
- Orchestrator (you or a meta-agent) manages wave transitions
- Cheap models for scouts, stronger model for synthesis + GTM translation

### Option B: Claude Code + Shell Scripts
- Shell scripts orchestrate Claude Code sessions
- Each agent = one Claude Code invocation
- Results written to shared filesystem

### Option C: n8n + API Calls
- Visual workflow in n8n
- HTTP requests to Claude/GPT/Gemini APIs
- Good for automated recurring runs

---

## Cost Model (Hermes Agent approach)

| Wave | Agents | Model | Est. Tokens | Est. Cost |
|------|--------|-------|-------------|-----------|
| Scouts (6) | 6 parallel | Cheap (Groq gpt-oss-20b) | ~50K total | ~$0.004 |
| Analysts (3) | 3 parallel | Mid (Gemini Flash) | ~30K total | ~$0.001 |
| Critics (3) | 3 parallel | Mid (Gemini Flash) | ~30K total | ~$0.001 |
| Synthesizer (1) | 1 | Strong (Claude Sonnet) | ~20K | ~$0.06 |
| GTM Translator (1) | 1 | Strong (Claude Sonnet) | ~15K | ~$0.045 |
| Evaluator (1) | 1 | Mid (Gemini Flash) | ~10K | ~$0.001 |
| Distribution (4) | 4 parallel | Mid (Gemini Flash) | ~40K total | ~$0.001 |
| **Total per run** | **18 agents** | | **~195K tokens** | **~$0.11** |

At <$0.15 per full research cycle, this can run daily.

---

## Swarm Size Guidelines

Based on testing and production experience:

| Use Case | Optimal Agents | Why |
|----------|---------------|-----|
| Quick research | 3-5 (scouts only) | Fast turnaround, good coverage |
| Full landscape scan | 18 (full swarm) | Deep coverage, all layers |
| Playbook generation | 5-8 (scouts + synthesizer + GTM) | Focused on one output |
| Competitive analysis | 8-10 (scouts + critics + synthesizer) | Deep critique needed |
| Ongoing monitoring | 6 (scouts + analysts, no synthesis) | Just track changes |

**Key insight**: More agents ≠ better results. The critic + evaluator layers matter more than raw scout count. Quality control > volume.

---

## Reproducing This

1. Install [Hermes Agent](https://hermes-agent.nousresearch.com)
2. Configure API keys (Claude, Groq, Gemini — at least one)
3. See `/research-swarm/prompts/` for each agent's system prompt
4. Run the orchestrator script: `python research-swarm/run_swarm.py`
5. Results land in `/research-swarm/output/`

The prompts are designed to be model-agnostic — swap in any LLM API.

---

## What This Swarm Has Researched

| Date | Topic | Output |
|------|-------|--------|
| 2026-07-10 | Agentic GTM landscape | [Initial landscape map](./output/2026-07-10-gtm-landscape.md) |
| 2026-07-10 | EU AI Act + sales gap | [Gap analysis](./output/2026-07-10-eu-ai-act-gap.md) |
| 2026-07-10 | Multi-agent frameworks | [Framework comparison](./output/2026-07-10-framework-analysis.md) |

*(More runs added over time. See output/ for full history.)*
