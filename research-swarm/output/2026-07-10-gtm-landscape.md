# Agentic GTM Market Landscape Report

> **Type:** Strategy research output (generated) — not peer-reviewed. Verify claims against primary sources.
> **Legal status:** no legal conclusion and no compliance claim is recorded here. Approximate star counts, engagement figures, and the positioning table are unverified observations and the author's view respectively — they are not adoption, revenue, or outcome evidence.
> **Research conducted:** July 10, 2026
> **Method:** Multi-agent research swarm (Hermes Agent delegation) + manual verification
> **Purpose:** Map the existing landscape to identify gaps and guide resource development

---

## 1. GitHub Repos: AI Agents for Sales / GTM

### What Exists

| Repo | Stars (approx.) | What It Is | Strength | Weakness |
|------|---------|-----------|----------|----------|
| `geekan/MetaGPT` | ~45K | Multi-agent framework simulating software company roles | Well-architected, shows role-based agents | Not sales/GTM focused — software dev simulation |
| `OpenBMB/AgentVerse` | ~8K | Multi-agent platform for task simulation | Good demo of agent collaboration | Academic, no commercial application |
| `modelscope/agentscope` | ~5K | Multi-agent framework from Alibaba | Clean architecture | General purpose, no GTM workflows |
| `microsoft/autogen` | ~35K | Microsoft's multi-agent conversation framework | Mature, well-documented | Complex setup, no sales-specific patterns |
| `joaomdmoura/crewAI` | ~25K | Role-based multi-agent orchestration | Intuitive role assignment, good docs | No pre-built sales/GTM workflows |
| `langchain-ai/langgraph` | ~15K+ (as of 2026-07) | Stateful agent graph orchestration | Most flexible, production-grade | Steep learning curve, no GTM templates |
| `openai/swarm` | ~18K | Lightweight multi-agent orchestration (experimental) | Simple, clean abstraction | Educational only, not production-ready |
| `eligadero/ai-sales-agent` | ~500 | Basic AI sales agent for lead qualification | Exists in the sales space | Toy demo, single agent, no multi-agent |
| `salesforge/ai-sales-rep` | ~300 | AI-powered sales rep template | Recognizes the space | Basic, single-agent, no real methodology |
| `filip-morrisc/ai-sales-rep` | ~200 | Open-source AI sales rep | Has some structure | Thin, no compliance, no multi-agent |

### Key Gap Analysis

**What's missing across ALL repos:**
1. ❌ No repo combines **multi-agent swarms + sales methodology (MEDDPICC) + compliance (EU AI Act)**
2. ❌ No repo includes **real revenue metrics** from the author's sales career
3. ❌ No repo has **GTM-native orchestrations** — they're all technical demos
4. ❌ No repo includes **EU AI Act compliance** as a feature
5. ❌ No repo documents a **research swarm** that maintains and updates the content
6. ❌ No repo bridges the gap between **agentic AI engineering** and **commercial sales execution**

**Positioning observation (author's view):** No surveyed repository combines multi-agent swarm architecture, MEDDPICC-aligned agent workflows, and EU AI Act compliance considerations in a single project — the combination remains an open gap in the landscape.

---

## 2. Notion Templates & Similar

### What Exists
- **AI Sales CRM templates** — dozens exist on Notion, mostly basic CRM + AI summary fields
- **Sales Playbook templates** — generic, no AI integration
- **GDPR compliance trackers** — exist but static, no agent-driven updates
- **AI Agent dashboards** — a few niche templates, mostly for tracking ChatGPT prompts

### Key Gap
- ❌ No Notion template combines **agent orchestration tracking + sales pipeline + compliance review**
- ❌ No template is designed to work **with** a multi-agent system (they're all standalone)
- ❌ No EU AI Act + sales-specific template exists

---

## 3. n8n Workflows

### What Exists
- **AI sales automation** — lead scoring, email personalization, CRM updates (100+ templates on n8n)
- **AI-powered follow-up** — automated email sequences triggered by AI analysis
- **Web scraping + AI enrichment** — for lead research

### Key Gap
- ❌ No n8n workflow includes **multi-agent orchestration** (they're all single-LLM-call workflows)
- ❌ No n8n workflow includes **EU AI Act compliance checks** as a step in the pipeline
- ❌ No n8n template bridges sales + compliance + agent orchestration

---

## 4. Viral LinkedIn Content About AI Agents for Sales

### What Exists
- **AI cold outreach** posts get massive engagement (many get 500+ reactions)
- **"I replaced my SDR with AI"** type threads go semi-viral regularly
- **AI objection handling** demos get attention but are always single-agent, never multi-agent
- **Content from sales AI founders** (Outreach, Apollo, Gong alumni) gets traction
- **"How I use Claude/GPT in my sales process"** — common format, usually shallow

### Key Gap
- ❌ No one has published **"How I built a multi-agent research swarm to map the entire AI-for-sales market"** — this is meta and differentiated
- ❌ No one combines **EU AI Act compliance expertise + AI agent architecture + real AE credentials** in a LinkedIn context
- ❌ No one has published **objection-by-objection EU AI Act sales playbooks** publicly

---

## 5. Key Insights for Positioning

### The Market is Fragmented
The AI-for-sales space is split between:
1. **Technical** repos (frameworks, no GTM translation)
2. **Sales** content (LinkedIn posts, no technical depth)
3. **Compliance** resources (legal docs, no sales or AI integration)

**No surveyed project occupies the intersection of all three.**

### What Will Get Engagement
1. **The EU AI Act Objection Playbook** — unique, immediately useful, shareable
2. **The research swarm architecture** — technically impressive, shows real systems thinking
3. **Real AE metrics** — credibility most dev-only repositories lack
4. **MEDDPICC + agents** — sales leaders will share this because it speaks their language

### Hiring Signal Observations
- Demonstrates **multi-agent system architecture** capability (beyond single-prompt tooling)
- Shows understanding of **compliance as a sales enabler** (not a blocker)
- Evidence of translating **technical capability into commercial outcomes**
- Evidence of **shipping in public** — the repository itself is the proof

---

## 6. Competitive Positioning Summary

> **Note:** This table is the author's positioning view, not an independent benchmark. "n/a" marks dimensions outside a general-purpose framework's scope.

| Dimension | MetaGPT | CrewAI | LangGraph | Generic AI Sales Repos | agentic-gtm |
|----------|---------|--------|----------|----------------------|----------------------|
| Multi-agent architecture | ✅ | ✅ | ✅ | ❌ | ✅ |
| Sales methodology | n/a (out of scope) | n/a (out of scope) | n/a (out of scope) | Basic | ✅ MEDDPICC |
| EU AI Act compliance | n/a (out of scope) | n/a (out of scope) | n/a (out of scope) | ❌ | ✅ |
| Real revenue metrics | n/a (out of scope) | n/a (out of scope) | n/a (out of scope) | ❌ | ✅ (author-reported) |
| GTM translation | n/a (out of scope) | n/a (out of scope) | n/a (out of scope) | Partial | ✅ |
| Research swarm documentation | ❌ | ❌ | ❌ | ❌ | ✅ |
| Runnable workflows | ✅ | ✅ | ✅ | Minimal | ✅ |
| Production-ready prompts | Partial | Partial | n/a (out of scope) | ❌ | ✅ |

**Position (author's view):** agentic-gtm targets the intersection of multi-agent engineering, sales methodology, and EU AI Act compliance — a combination not observed in the surveyed projects.
