# Agentic GTM — Architecture & System Designs

This section documents the system architectures behind the multi-agent workflows in this repo. All diagrams use Mermaid for easy viewing on GitHub.

## Key Architectures

### 1. Research Swarm Architecture
The full research swarm that powers this repo. See [full architecture](../research-swarm/README.md).

### 2. Sales Pipeline Orchestrator
A multi-agent system that handles the full sales pipeline from inbound to close.

```mermaid
graph TD
    IN[Inbound Signal] --> CL[Classifier Agent]
    CL -->|enterprise| RES[Research Agent]
    CL -->|SMB| QC[Quick Qualification Agent]
    CL -->|noise| DB[Discard/Log]
    
    RES --> ENR[Enrichment Agent]
    ENR --> SCORE[Scoring Agent]
    QC --> SCORE
    SCORE --> OUT[Outreach Agent]
    OUT --> TRACK[Tracking Agent]
    TRACK --> HUMAN[AE Review]
```

### 3. Compliance Review System
Architecture for the EU AI Act compliance review process that supports the objection playbook.

```mermaid
graph TD
    deal[New Deal in EU] --> assess[Risk Assessment Agent]
    assess -->|prohibited| block[Block & Advise]
    assess -->|high-risk| doc[Documentation Agent]
    assess -->|limited|minimal[Minimal Compliance Agent]
    assess -->|minimal| proceed[Proceed Standard]
    
    doc --> art9[Article 9: Risk Mgmt]
    doc --> art10[Article 10: Data Governance]
    doc --> art11[Article 11: Tech Docs]
    doc --> art12[Article 12: Record-Keeping]
    doc --> art13[Article 13: Transparency]
    doc --> art14[Article 14: Human Oversight]
    doc --> art15[Article 15: Cybersecurity]
    
    art9 & art10 & art11 & art12 & art13 & art14 & art15 --> compile[Compliance Pack Compiler]
    compile --> review[DPO Review Agent]
    review --> ready[Deal Ready to Close]
```

### 4. Hermes Agent Delegation Architecture
How Hermes orchestrates sub-agents for the research swarm.

```mermaid
graph TD
    H[Hermes Agent - Orchestrator] -->|delegate_task| S1[Scout 1]
    H -->|delegate_task| S2[Scout 2]
    H -->|delegate_task| S3[Scout 3]
    H -->|delegate_task| A1[Analyst 1]
    H -->|delegate_task| A2[Analyst 2]
    H -->|delegate_task| C1[Critic 1]
    H -->|delegate_task| C2[Critic 2]
    H -->|delegate_task| SYN[Synthesizer]
    
    S1 & S2 & S3 --> A1 & A2
    A1 & A2 --> C1 & C2
    C1 & C2 --> SYN
    SYN --> H
```

---

## Design Principles

1. **Cheap scouts, strong synthesizers** — Scouts only need to find and summarize. Synthesizers need deep reasoning.
2. **Quality gates over volume** — An evaluator agent preventsPublished garbage.
3. **GTM translation layer** — Every technical output passes through a GTM translator before publishing.
4. **Cost visibility** — Every architecture includes a cost model so you know what it costs to run.
5. **Human-in-the-loop** — For sales workflows, agents prepare; humans decide on deals > $X.
