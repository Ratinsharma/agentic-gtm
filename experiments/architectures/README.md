# Agentic GTM — Architecture & System Designs

This section documents the system architectures behind the multi-agent workflows in this repo. All diagrams use Mermaid for easy viewing on GitHub.

## Key Architectures

### 1. Research Swarm Architecture
The full research swarm that powers this repo. See [full architecture](../../research-swarm/README.md).

The diagram below mirrors the implemented pipeline in `orchestrator/run_swarm.py`: 11 agents per run across 6 waves (4 scouts + 2 analysts + 2 critics + synthesizer + GTM translator + evaluator).

```mermaid
graph TD
    ORCH["Orchestrator (run_swarm.py)"]

    subgraph W1["Wave 1 — Scouts (parallel)"]
        S1[GitHub Scout]
        S2[arXiv Scout]
        S3[Product Hunt Scout]
        S4[Blog Scout]
    end

    subgraph W2["Wave 2 — Analysts (parallel, after scouts)"]
        A1[Pattern Analyst]
        A2[Gap Analyst]
    end

    subgraph W3["Wave 3 — Critics (parallel, after analysts)"]
        C1[Quality Critic]
        C2[Commercial Critic]
    end

    subgraph W4["Wave 4 — Synthesizer"]
        SYN[Synthesizer]
    end

    subgraph W5["Wave 5 — GTM Translator"]
        GTM[GTM Translator]
    end

    subgraph W6["Wave 6 — Evaluator"]
        EV[Evaluator]
    end

    ORCH --> W1
    W1 -->|"wait for all"| W2
    W2 -->|"wait for all"| W3
    W3 -->|"wait for all"| W4
    W4 --> W5
    W5 --> W6
    EV -->|"APPROVED / RETURN → proceed"| DONE[Run Complete]
    EV -.->|"designed gate loop: score below 4/5 → Wave 4 (not yet wired)"| SYN

    class S1,S2,S3,S4 scout
    class A1,A2 analyst
    class C1,C2 critic
    class SYN synth
    class GTM translator
    class EV evaluator
    class DONE out

    classDef scout fill:#DBEAFE,stroke:#1D4ED8,color:#1E3A8A
    classDef analyst fill:#EDE9FE,stroke:#6D28D9,color:#4C1D95
    classDef critic fill:#FEF3C7,stroke:#B45309,color:#78350F
    classDef synth fill:#DCFCE7,stroke:#15803D,color:#14532D
    classDef translator fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    classDef evaluator fill:#FEE2E2,stroke:#B91C1C,color:#7F1D1D
    classDef out fill:#F3F4F6,stroke:#4B5563,color:#1F2937
```

**Legend:** blue = Scouts · purple = Analysts · amber = Critics · green = Synthesizer · teal = GTM Translator · rose = Evaluator · grey = Orchestrator / terminal · dashed arrow = designed gate loop-back (not yet wired in `run_swarm.py`). Planned roles (X/Twitter + LinkedIn scouts, Adoption Analyst, Compliance Critic, Distribution) extend this pipeline — see the [full architecture](../../research-swarm/README.md).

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

    class IN trigger
    class CL,RES,QC,ENR,SCORE,OUT,TRACK agent
    class HUMAN human
    class DB term

    classDef trigger fill:#DBEAFE,stroke:#1D4ED8,color:#1E3A8A
    classDef agent fill:#EDE9FE,stroke:#6D28D9,color:#4C1D95
    classDef human fill:#FEF3C7,stroke:#B45309,color:#78350F
    classDef term fill:#F3F4F6,stroke:#4B5563,color:#1F2937
```

Legend: blue = signal · purple = agents · amber = human decision · grey = discard/log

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

    class deal trigger
    class assess,doc,minimal,compile,review agent
    class art9,art10,art11,art12,art13,art14,art15 work
    class block risk
    class proceed,ready out

    classDef trigger fill:#DBEAFE,stroke:#1D4ED8,color:#1E3A8A
    classDef agent fill:#EDE9FE,stroke:#6D28D9,color:#4C1D95
    classDef work fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    classDef risk fill:#FEE2E2,stroke:#B91C1C,color:#7F1D1D
    classDef out fill:#DCFCE7,stroke:#15803D,color:#14532D
```

Legend: blue = entry · purple = agents · teal = article workstreams · rose = blocked · green = cleared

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

    class S1,S2,S3 scout
    class A1,A2 analyst
    class C1,C2 critic
    class SYN synth
    class H orch

    classDef scout fill:#DBEAFE,stroke:#1D4ED8,color:#1E3A8A
    classDef analyst fill:#EDE9FE,stroke:#6D28D9,color:#4C1D95
    classDef critic fill:#FEF3C7,stroke:#B45309,color:#78350F
    classDef synth fill:#DCFCE7,stroke:#15803D,color:#14532D
    classDef orch fill:#F3F4F6,stroke:#4B5563,color:#1F2937
```

Legend: blue = Scouts · purple = Analysts · amber = Critics · green = Synthesizer · grey = Orchestrator

---

## Design Principles

1. **Cheap scouts, strong synthesizers** — Scouts only need to find and summarize. Synthesizers need deep reasoning.
2. **Quality gates over volume** — An evaluator agent prevents published garbage.
3. **GTM translation layer** — Every technical output passes through a GTM translator before publishing.
4. **Cost visibility** — The research swarm ships a full cost model (see [research-swarm README](../../research-swarm/README.md)); other architectures document cost where applicable.
5. **Human-in-the-loop** — For sales workflows, agents prepare; humans decide on deals > $X.
