# The Multi-Agent Research Swarm

> **How every asset in this repo gets researched, validated, and built.**

This document describes the flagship multi-agent research workflow that powers `agentic-gtm`. It's a working system — runnable from this repo with Python and API keys — and a public demonstration of multi-agent orchestration applied to GTM problems. Where a design exists but is not yet wired into code, it's labeled **planned** or **enforcement in progress**.

---

## Architecture Overview

```mermaid
graph TD
    ORCH["Orchestrator (run_swarm.py)"]

    subgraph W1["Wave 1 — Scouts (parallel)"]
        B1[GitHub Scout]
        B2[arXiv Scout]
        B3["X/Twitter Scout (planned)"]
        B4[Product Hunt Scout]
        B5[Blog Scout]
        B6["LinkedIn Scout (planned)"]
    end

    subgraph W2["Wave 2 — Analysts (parallel, after scouts)"]
        C1[Pattern Analyst]
        C2["Adoption Analyst (planned)"]
        C3[Gap Analyst]
    end

    subgraph W3["Wave 3 — Critics (parallel, after analysts)"]
        D1[Quality Critic]
        D2[Commercial Critic]
        D3["Compliance Critic (planned)"]
    end

    subgraph W4["Wave 4 — Synthesizer"]
        E[Synthesizer]
    end

    subgraph W5["Wave 5 — GTM Translator"]
        F[GTM Translator]
    end

    subgraph W6["Wave 6 — Evaluator"]
        G[Evaluator]
    end

    subgraph W7["Wave 7 — Distribution (planned)"]
        H["Distribution Agents (planned)"]
        H1[Markdown]
        H2[LinkedIn Thread]
        H3[Notion Template]
        H4[Diagram]
        H --> H1
        H --> H2
        H --> H3
        H --> H4
    end

    ORCH --> W1
    W1 -->|"wait for all"| W2
    W2 -->|"wait for all"| W3
    W3 -->|"wait for all"| W4
    W4 --> W5
    W5 --> W6
    W6 -.->|"planned: publish"| W7
    G -.->|"designed gate loop: score below 4/5 → Wave 4 (not yet wired)"| E

    class ORCH orch
    class B1,B2,B4,B5 scout
    class B3,B6,C2,D3 planned
    class C1,C3 analyst
    class D1,D2 critic
    class E synth
    class F translator
    class G evaluator
    class H,H1,H2,H3,H4 planned

    classDef orch fill:#F3F4F6,stroke:#4B5563,color:#1F2937
    classDef scout fill:#DBEAFE,stroke:#1D4ED8,color:#1E3A8A
    classDef analyst fill:#EDE9FE,stroke:#6D28D9,color:#4C1D95
    classDef critic fill:#FEF3C7,stroke:#B45309,color:#78350F
    classDef synth fill:#DCFCE7,stroke:#15803D,color:#14532D
    classDef translator fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    classDef evaluator fill:#FEE2E2,stroke:#B91C1C,color:#7F1D1D
    classDef planned fill:#F9FAFB,stroke:#9CA3AF,color:#4B5563,stroke-dasharray: 5 5
```

Nodes marked *(planned)* are designed but not yet wired into `orchestrator/run_swarm.py`.

**Legend:** grey = Orchestrator · blue = Scouts · purple = Analysts · amber = Critics · green = Synthesizer · teal = GTM Translator · rose = Evaluator · grey dashed = planned (designed, not wired into `orchestrator/run_swarm.py`) · dashed arrow = designed gate loop-back / planned hand-off.

## Agent Roles

### Layer 1: Scouts (Parallel)
Each scout agent runs independently and simultaneously, sweeping a different source for relevant material.

| Agent | Source | Target | Status |
|-------|--------|--------|--------|
| GitHub Scout | GitHub trending, search | Repos with 100+ stars related to AI agents, sales automation, GTM | Implemented |
| arXiv Scout | arxiv.org | Papers on multi-agent systems, LLM orchestration, agent benchmarks | Implemented |
| X/Twitter Scout | X search | Viral threads about AI agents for sales, GTM workflows | Planned — prompt exists, not wired into the orchestrator |
| Product Hunt Scout | Product Hunt | New AI agent tools launching, especially sales/GTM focused | Implemented |
| Blog Scout | Company engineering blogs | How Anthropic, OpenAI, LangChain, etc. recommend building agents | Implemented |
| LinkedIn Scout | LinkedIn posts | High-engagement content about AI in sales | Planned — prompt exists, not wired into the orchestrator |

### Layer 2: Analysts (Parallel, After Scouts)
Analysts process scout outputs in parallel.

| Agent | Function | Status |
|-------|----------|--------|
| Pattern Analyst | Identifies recurring patterns across findings (what everyone is doing) | Implemented |
| Adoption Analyst | Gauges real adoption/traction (stars, forks, mentions, user counts) | Planned |
| Gap Analyst | Identifies what's missing — especially GTM-specific, compliance, and commercial translation gaps | Implemented |

### Layer 3: Critics (Parallel, After Analysts)
Critics ruthlessly evaluate existing solutions.

| Agent | Function | Status |
|-------|----------|--------|
| Quality Critic | Is the code/workflow actually good? Production-ready or toy? | Implemented |
| Commercial Critic | Does this translate to revenue? Would a real AE use this? | Implemented |
| Compliance Critic | Does this handle regulatory concerns (EU AI Act, GDPR, etc.)? | Planned |

### Layer 4: Synthesizer (After Critics)
Takes analyst + critic outputs and designs superior versions.

### Layer 5: GTM Translator (After Synthesis)
Converts technical designs into:
- Sales playbooks (MEDDPICC-integrated)
- Objection handling scripts
- Pipeline automation workflows
- Compliance-aware selling guides

### Layer 6: Evaluator (After GTM Translation)
Scores each output on:
- Actionability (1-5): Can someone use this today?
- Differentiation (1-5): Is this better than what exists?
- Credibility (1-5): Does this demonstrate real expertise?
- Engagement potential (1-5): Will this drive LinkedIn/inbound?
- Commercial impact (1-5): Does this connect to revenue?

Designed gate: 4/5 average to publish. **Enforcement in progress** — the evaluator produces a score and an APPROVED / RETURN / REJECT decision (saved to `wave6_evaluation.json`), but `orchestrator/run_swarm.py` does not yet block or loop on that score.

### Layer 7: Distribution (After Evaluation)
Formats the approved content for:
- Markdown (repo)
- LinkedIn thread
- Notion template structure
- Diagram generation
- Video script

**Status: Planned** — not implemented; the current pipeline ends at the Evaluator.

---

## Orchestration Pattern

```
Wave 1: All scouts fire in parallel
        (4 implemented: GitHub, arXiv, Product Hunt, Blog;
         X/Twitter + LinkedIn planned)
  → Wait for all
Wave 2: All analysts process in parallel
        (2 implemented: Pattern, Gap; Adoption planned)
  → Wait for all
Wave 3: All critics evaluate in parallel
        (2 implemented: Quality, Commercial; Compliance planned)
  → Wait for all
Wave 4: Synthesizer runs (1 agent, takes all prior outputs)
Wave 5: GTM Translator runs (1 agent)
Wave 6: Evaluator runs (1 agent)
  → Designed: if score < 4/5, loop back to Wave 4 with feedback
  → Actual: score is recorded; no loop or gate yet (enforcement in progress)
Wave 7: Distribution agents fire in parallel (4 agents) — planned, not implemented
  → Publish
```

The current implementation runs **11 agents per cycle** (4 scouts + 2 analysts + 2 critics + synthesizer + translator + evaluator), not the 18 of the full design.

## Implementation

The runnable implementation in this repo is the Python orchestrator (`orchestrator/run_swarm.py`, console script `agentic-gtm-swarm`) — see *Reproducing This* below. The options below are alternative or complementary ways to run the same wave pattern; none is a prerequisite.

### Option A: Hermes Agent (alternative)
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

Estimates below model the **full designed swarm** (18 agent slots, including planned roles); a current implementation run executes 11 agents. Figures are list-price back-of-envelope estimates, **not measured** (see [benchmarks/](../benchmarks/)).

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

The dollar column was not recomputed. Python defaults in `orchestrator/config.py` are now `claude-haiku-5-5` (cheap) and `claude-sonnet-5-5` (strong). The labels and dollars above are the older Hermes back-of-envelope, still not measured.

Estimated at <$0.15 per full research cycle — pending measurement in Experiment 3 (see [benchmarks/](../benchmarks/)). The "<$0.15" figure was not recomputed for the current model ids.

---

## Swarm Size Guidelines

Hypotheses pending Experiment 1 (see [benchmarks/](../benchmarks/)):

| Use Case | Optimal Agents | Why |
|----------|---------------|-----|
| Quick research | 3-5 (scouts only) | Fast turnaround, good coverage |
| Full landscape scan | 18 (full swarm) | Deep coverage, all layers |
| Playbook generation | 5-8 (scouts + synthesizer + GTM) | Focused on one output |
| Competitive analysis | 8-10 (scouts + critics + synthesizer) | Deep critique needed |
| Ongoing monitoring | 6 (scouts + analysts, no synthesis) | Just track changes |

Agent counts describe the **designed** swarm; 11 agents run today (4 scouts, 2 analysts, 2 critics, synthesizer, translator, evaluator).

**Hypothesis (pending Experiment 1)**: More agents ≠ better results. The critic + evaluator layers are expected to matter more than raw scout count — quality control over volume. Not yet benchmark-verified.

---

## Reproducing This

Self-contained — **no Hermes Agent required** (that's one optional way to run the same waves; see Implementation above).

1. Create a virtualenv and install (Python 3.10+):

   ```bash
   python -m venv .venv
   # macOS/Linux: source .venv/bin/activate
   # Windows: .venv\Scripts\activate
   pip install -e ".[dev]"
   ```

2. Copy `.env.example` to `.env` and fill in the provider keys for the tiers you'll use (loaded automatically via `python-dotenv`):

   - `GROQ_API_KEY` — cheap tier (scouts)
   - `GEMINI_API_KEY` — mid tier (analysts, critics, evaluator)
   - `ANTHROPIC_API_KEY` — strong tier (synthesizer, GTM translator)

   `ModelRouter` raises `MissingAPIKeyError` naming the exact variable when a configured provider's key is unset — there is no cross-provider fallback.

3. Run from the repo root — either entry point:

   ```bash
   python -m orchestrator.run_swarm "your research prompt" --output research-swarm/output
   # or, after pip install -e .:
   agentic-gtm-swarm "your research prompt" --output research-swarm/output
   ```

   The CLI's default output path is `../research-swarm/output`; pass `--output research-swarm/output` explicitly to write inside the repo.

4. Results land in `research-swarm/output/<run-id>-<slug>/` as wave JSON files plus `full_output.json`. The dated files in [`output/`](./output/) are curated samples, not an automated run log.

5. Agent system prompts: see [`prompts/`](./prompts/) — model-agnostic, swappable across LLM APIs.

---

## What This Swarm Has Researched

| Date | Topic | Output |
|------|-------|--------|
| 2026-07-10 | Agentic GTM landscape | [Initial landscape map](./output/2026-07-10-gtm-landscape.md) |
| 2026-07-10 | EU AI Act + sales gap | [Gap analysis](./output/2026-07-10-eu-ai-act-gap.md) |
| 2026-07-10 | Multi-agent frameworks | [Framework comparison](./output/2026-07-10-framework-analysis.md) |

*(Dated sample outputs only — not a continuous run history. See [`output/`](./output/) for everything committed.)*
