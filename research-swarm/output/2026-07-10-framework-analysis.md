# Multi-Agent Framework Landscape & Analysis

> **Type:** Strategy research output (generated) — not peer-reviewed. Verify claims against primary sources.
> **Research limitation:** Framework rankings, adoption labels, momentum descriptions, and differentiation statements below are unverified observations from this generated scan. They are not production, adoption, quality, or outcome evidence.
> **Legal status:** no legal conclusion, and no compliance or revenue claim, is recorded here. Nothing in this output supports a customer-facing representation.
> **Purpose:** Identify which frameworks and patterns to reference, build upon, and showcase for maximum credibility

---

## 1. Framework Landscape

### Tier 1: Production-Ready, Widely Adopted

#### LangGraph (langchain-ai)
- **Maker:** LangChain team
- **Stars:** ~15K+ (as of 2026-07)
- **What it is:** Stateful, graph-based agent orchestration framework. Agents are nodes; state flows through edges.
- **Strengths:** Most flexible, production-grade, supports complex stateful flows, retry logic, streaming
- **Weaknesses:** Steep learning curve, verbose, LangChain ecosystem lock-in concerns
- **Best for:** Complex multi-agent workflows with state management, production systems
- **Momentum:** 📈 Strong — becoming the "serious" choice for production agents
- **Relevance to agentic-gtm use cases:** Reference as the "if you need heavy-duty stateful orchestration" option. The research swarm could be implemented in LangGraph.

#### CrewAI (joaomdmoura)
- **Maker:** João Moura (indie → well-funded company)
- **Stars:** ~25K+
- **What it is:** Role-based multi-agent framework. Define agents with roles, goals, and tools; they collaborate.
- **Strengths:** Intuitive (define agents like team members), good docs, active community
- **Weaknesses:** Less granular control than LangGraph, can be verbose for simple tasks
- **Best for:** Role-based delegation patterns, "team" simulation, content workflows
- **Momentum:** 📈 Strong — popular for business/sales use cases because of the role metaphor
- **Relevance to agentic-gtm use cases:** high — the role-based pattern maps to a research swarm (scout, analyst, critic, synthesizer, GTM translator). Reference prominently.

#### Microsoft AutoGen
- **Maker:** Microsoft Research
- **Stars:** ~35K+
- **What it is:** Multi-agent conversation framework. Agents talk to each other in conversation threads.
- **Strengths:** Mature, well-supported, good for conversational/debate patterns
- **Weaknesses:** Conversation-based model is limiting (not all workflows are conversations), setup complexity
- **Best for:** Debate swarms, conversational agent interactions, research discussion
- **Momentum:** 📊 Stable — established but not growing as fast as CrewAI/LangGraph
- **Relevance to agentic-gtm use cases:** Reference for debate swarm pattern. Not a primary recommendation.

### Tier 2: Lightweight / Educational

#### OpenAI Swarm
- **Maker:** OpenAI (experimental)
- **Stars:** ~18K+
- **What it is:** Lightweight multi-agent abstraction. Minimal code, agents hand off to each other.
- **Strengths:** Dead simple, clean abstraction, easy to understand
- **Weaknesses:** Educational/experimental, not production-ready, limited features
- **Best for:** Learning, prototyping, simple handoff patterns
- **Momentum:** 📉 Fading — was a learning moment; people moved to production frameworks
- **Relevance to agentic-gtm use cases:** Reference as "the simplest mental model" for multi-agent. Good for explaining concepts.

#### Semantic Kernel (Microsoft)
- **Maker:** Microsoft
- **Stars:** ~20K+ (but mixed across SDKs)
- **What it is:** Integration framework for AI in enterprise apps. Not purely multi-agent but supports orchestration.
- **Strengths:** Enterprise integration, multi-language (C#, Python, Java), planner support
- **Weaknesses:** Not multi-agent focused, enterprise-heavy, less community momentum in agent space
- **Best for:** Enterprise integration scenarios, .NET shops
- **Momentum:** 📊 Stable — serves enterprise but not the "cool" agent community
- **Relevance to agentic-gtm use cases:** low — mention as an enterprise option but not central.

#### Hermes Agent (Nous Research)
- **Maker:** Nous Research
- **What it is:** AI agent platform with multi-agent delegation, persistent memory, skills system, tool integration.
- **Strengths:** Built-in delegation (used in this research workflow), persistent memory, skill management, cron jobs, model-agnostic
- **Weaknesses:** Younger ecosystem, smaller community than LangGraph/CrewAI
- **Best for:** Orchestrating multi-agent workflows with diverse tools, personal agent systems
- **Momentum:** 📈 Growing — strong for personal agent and delegation use cases
- **Relevance to agentic-gtm use cases:** high — this is the tool used to run the research swarm; document real usage.

### Tier 3: Emerging / Niche

#### Magentic-One (Microsoft)
- **Maker:** Microsoft Research
- **What it is:** Generalist multi-agent system for complex tasks. Web browsing + file system + coding agents.
- **Strengths:** Shows strong agentic loop patterns, good benchmark results on GAIA
- **Weaknesses:** Research project, not fully open for production use
- **Relevance to agentic-gtm use cases:** Reference for benchmark awareness.

#### Claude Code (Anthropic)
- **Maker:** Anthropic
- **What it is:** CLI-based coding agent that can build features, fix bugs, run tests. Not multi-agent per se but can be orchestrated.
- **Strengths:** Excellent code generation, accessible via CLI, integrates with Claude's reasoning
- **Relevance to agentic-gtm use cases:** high — Ratin uses Claude Code as a primary tool; reference as part of the toolchain.

#### AgentScope (Alibaba/modelscope)
- **Maker:** Alibaba
- **Stars:** ~5K+
- **What it is:** Multi-agent framework from Alibaba. Flexible architecture.
- **Relevance to agentic-gtm use cases:** low — mention for completeness but not core.

---

## 2. Swarm Orchestration Patterns

### Pattern Popularity (by public documentation frequency)

| Pattern | Documentation Frequency | Production Use | Complexity |
|---------|------------------------|---------------|-----------|
| **Hierarchical / Orchestrator-Worker** | High | Very common | Medium |
| **Pipeline / Sequential** | High | Very common | Low |
| **Research Swarm (Parallel → Synthesis)** | Medium | Growing | Medium |
| **Debate / Adversarial** | Medium | Niche | Medium |
| **Router / Classifier** | Medium | Common | Low |
| **Quality Gate** | Low | Underused | Medium |

### Pattern Details

#### Hierarchical (Orchestrator → Workers) 
The most common pattern. One agent delegates to multiple workers. This is what Hermes Agent does with `delegate_task`.

**Why popular:** Natural mental model (manager → team), easy to implement, parallelizable.

#### Pipeline (Sequential Processing)
Agents in sequence, each handling one transformation. Classic for sales: lead → qualify → enrich → score → outreach.

**Why popular:** Simple, debuggable, maps to existing business processes.

#### Research Swarm (Parallel Scouts → Analysis → Synthesis)
Multiple parallel scouts gather info → analysts process → synthesizer creates output. This is the flagship pattern of the agentic-gtm research swarm.

**Why it's differentiated:** Most people don't build this pattern publicly. It's more complex but produces higher quality research output. Documenting it publicly is itself a credibility signal.

#### Debate (Adversarial Agents)
Two agents argue opposing views; a judge synthesizes. Great for objection handling prep and competitive analysis.

**Why niche but powerful:** Shows sophisticated systems thinking. Research papers (like the multi-agent debate work from Google DeepMind/CMU) validate this approach.

#### Router (Classifier → Specialists)
One agent classifies input; routes to the right specialist. Natural for sales (enterprise → enterprise agent, SMB → SMB agent).

#### Quality Gate (Producer → Critics → Publisher)
One produces, critics evaluate, publisher releases if all pass. This is built into the agentic-gtm research swarm as the evaluator layer.

---

## 3. Public Documentation for Credibility — Best Practices

### What Makes Repos Gain Credibility

Studying patterns from repos that gained professional traction:

| Element | Why It Works |
|---------|-------------|
| **Real architecture diagrams** | Shows systems thinking, not just prompting |
| **Production cost models** | Shows commercial awareness |
| **Runnable examples** | Not just docs — actual code that works |
| **Measured outcomes** | Metrics, benchmarks, real results |
| **Honest limitations** | Acknowledging what doesn't work builds trust |
| **Narrative framing** | A clear "why this was built" story outperforms generic "this is a framework for..." framing |
| **Intersection of domains** | Combining 2+ domains (e.g., AI + sales) shows depth |

### What Kills Credibility
- Link dumps without commentary
- Toy demos with no production relevance
- "I used ChatGPT to do X" (not agentic, not interesting)
- No documentation of architecture or decision process
- Pure marketing content disguised as technical content

---

## 4. Anthropic's Multi-Agent Guidance

### Known Anthropic Recommendations

From Anthropic's published material and Claude documentation:

1. **Tool use is core:** Anthropic strongly recommends building agentic systems via tool use (function calling), not pure conversation. Claude's tool-use API is the foundation.

2. **Iterative agent loop:** The pattern Anthropic recommends is: Tool call → Tool result → Claude processes → Next tool call → ... until complete. This is the "agentic loop."

3. **Sub-agent delegation for context management:** Anthropic's own documentation references the pattern of dispatching tasks to sub-agents with isolated context windows — exactly what Hermes Agent implements.

4. **Claude Code as a demonstration:** Claude Code itself IS Anthropic's reference implementation of an agentic system — it uses the agentic loop, tool use, file system access, and can work with delegation.

5. **Prompt caching for cost efficiency:** When running multi-agent systems, Anthropic recommends prompt caching to reduce costs with repeated system prompts.

6. **Sonnet for synthesis, Haiku for speed:** In multi-agent setups, use cheaper/faster models for scout/gathering tasks and stronger models for synthesis and reasoning.

**Key insight:** The agentic-gtm research swarm architecture (cheap scouts → strong synthesizer) aligns with Anthropic's own recommended practices — worth calling out in the repository.

---

## 5. Relevant Multi-Agent Benchmarks

| Benchmark | Origin | What It Tests | Relevance |
|-----------|--------|--------------|-----------|
| **GAIA** | Meta AI / HuggingFace | General AI assistant capability on real-world tasks | Reference for agent capability evaluation |
| **AgentBench** | Tsinghua | Multi-agent interaction in various environments | Reference for orchestration patterns |
| **SWE-bench** | Princeton | Can agents solve real GitHub issues? | Reference for coding agents |
| **Multi-agent debate studies** | Google DeepMind / CMU | Debate pattern improves reasoning | Reference for a debate swarm pattern |
| **MINT** | various | Multi-turn interaction evaluation | Reference for agent conversation quality |

**Differentiation opportunity:** Running an original benchmark — "swarm size vs. quality/cost" — would contribute new data to the conversation. This scan did not identify a public GTM-space benchmark establishing this comparison. Treat it as an open research opportunity, not evidence of novelty.

---

## 6. GTM/Sales-Specific Agent Work (What Exists)

### The Landscape is BARE

| Exists | Type | Strength | Weakness |
|--------|------|----------|----------|
| AI cold outreach generators | Tools/scripts | Basic need met | Single-agent, no methodology |
| Lead scoring with LLMs | Demos | Shows the pattern | Not production, no multi-agent |
| CRM data enrichment via AI | n8n/Make workflows | Practical automation | Single-LLM calls, not multi-agent |
| Sales call analysis (Gong/Chorus) | SaaS platforms | Mature commercial product | Proprietary, not open, no agent architecture |
| "ChatGPT for sales" courses | Educational | Beginner awareness | Not agentic, not multi-agent, not production |

**This scan did not identify:** a public example of a multi-agent GTM workflow, MEDDPICC-integrated agent system, compliance-aware selling agent, or documented sales-agent swarm with real metrics. This is a research limitation, not proof of absence.

This is the gap the agentic-gtm project targets.

---

## 7. Strategic Recommendations

### What to Reference in the Repository
1. **CrewAI** — closest to the agentic-gtm pattern (role-based agents). Reference as an alternate implementation.
2. **LangGraph** — mention as a production-grade option for stateful orchestration
3. **Hermes Agent** — the tool actually used. Document real usage extensively.
4. **Claude Code** — part of Ratin's toolchain. Mention authentically.
5. **Anthropic's guidance** — cite their published recommendations to show alignment
6. **Multi-agent debate research** — cite the Google DeepMind/CMU work for credibility

### What to NOT Reference
There is no need to explain every framework. Focus on what is actually used, not comprehensive coverage. Depth > breadth.

### What to Build
1. **Research swarm implementation** — runnable, documented, real
2. **Benchmarks** — original data on swarm size, model routing, cost
3. **GTM patterns** — the 6 patterns in workflows/ are already differentiated

### Positioning
The repository could state what it is and is not: "This is not a framework tutorial. It documents what was built, with which frameworks, and the design decisions and limitations behind it." It should not state or imply that the work drives revenue or produces a compliance outcome — no such evidence exists in this repo, and no qualified counsel has reviewed the material. See [../../playbooks/CLAIM-REGISTER.md](../../playbooks/CLAIM-REGISTER.md).
