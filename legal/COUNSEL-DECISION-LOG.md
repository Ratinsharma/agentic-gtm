# Counsel Decision Log — DRAFT

> **DRAFT — requires qualified counsel. This is not legal advice.** No row in this log has been decided. No lawyer has reviewed this repository's legal material. A blank decision column means the question is open, not that the answer is "no" and not that the default is acceptable.

This is the single place where a `counsel_status` may change. Code, cards, playbooks, and templates all point here. If a decision is not recorded in this log, the corresponding material is `pending` — regardless of test results, release state, or drill scores.

## Document control

| Field | Value |
|-------|-------|
| Status | DRAFT — no decisions recorded |
| Owner | Ratin Sharma (repo owner) |
| Counsel reviewer | `[PLACEHOLDER — no lawyer engaged yet]` |
| Created | 2026-09-27 |
| Review by | 2026-12-27 |
| As-of for repo regulatory reading | 2026-09-22 (EUR-Lex 32024/1689 as amended by 32026/1744) |

## How to use this log

1. Raise a `CD-###` row for every legal question. The register of open blockers is in [../playbooks/CLAIM-REGISTER.md](../playbooks/CLAIM-REGISTER.md); each blocker there points at a `CD-###` here.
2. Counsel fills **Decision**, **Decided by**, and **Date**. Until they do, `Status` stays `open`.
3. A decision applies only to the scope written in the Decision column. If the use case, channel, vendor, or date changes, raise a new row.
4. Where a decision is "approved subject to conditions", the conditions are part of the decision and belong in the Decision cell, not in a follow-up email.

## Status vocabulary

| Status | Meaning |
|--------|---------|
| `open` | Raised, not yet decided. Material depending on it is `pending` and must not be used externally. |
| `decided` | Counsel has recorded a decision. Only the named lawyer, on the recorded date, set this. |
| `decided — conditions` | Approved subject to the conditions in the Decision cell. |
| `rejected` | Counsel declined the proposed position. The dependent material must be changed, not reworded. |
| `superseded` | A later row replaced this one. Kept for history. |

## Open decisions

| ID | Question | Why it is open | Depends on | Affects | Status | Decision | Decided by | Date |
|----|----------|----------------|------------|---------|--------|----------|------------|------|
| `CD-001` | Which removed claims (CR-016 to CR-021) may be restored, and on what evidence? | No source material exists in this repo for any of them | Evidence the business can produce | `playbooks/CLAIM-REGISTER.md` | open | — | — | — |
| `CD-002` | Who is the controller (legal name, registered address), is a DPO appointed, and is the Art 14 notice wording and the LinkedIn first-touch pattern approved? | Controller identity is a placeholder throughout; the notice does not fit a 300-character LinkedIn request, so the pattern needs a decision | Business records; controller identity | `playbooks/ireland-ae-outbound-sequence.md`, `playbooks/PRIVACY-NOTICE-DRAFT.md`, `legal/DSR-ERASURE-PROCEDURE.md` | open | — | — | — |
| `CD-003` | Is Art 6(1)(f) legitimate interests an available basis for the Ireland B2B outbound motion, and does the completed LIA support it? | The repo holds a proposed position, not an assessment | `legal/LIA-TEMPLATE.md`; targeting, sources, and channel choices | `playbooks/ireland-ae-outbound-sequence.md`, `legal/LIA-TEMPLATE.md` | open | — | — | — |
| `CD-004` | Which outbound channel and consent position are approved under S.I. 336/2011 Reg 13, including the use of Apollo.io, Hunter.io, and LinkedIn Sales Navigator as data sources? | The playbook states the gate but records no approved channel | Counsel's view of the Regulation and of the tools' terms | `playbooks/ireland-ae-outbound-sequence.md`, `playbooks/call-block.md` | open | — | — | — |
| `CD-005` | Which Art 99 tier and adjustment or cap questions apply to this undertaking, and what may be said about penalties externally? | The repo publishes the ceilings and marks the tier, Art 99(6) adjustment, undertaking cap, and SME/start-up cap questions `UNVERIFIED` | Undertaking turnover and size; the facts of any actual breach | `orchestrator/compliance_checker.py`, `playbooks/eu-ai-act-objection-playbook/README.md`, `playbooks/call-block.md` | open | — | — | — |
| `CD-006` | What is the current Irish Art 70 designation instrument, and which body is the competent authority for a given system? | The roster in code is provisional and unverified; two names in an earlier revision could not be verified as Irish bodies and were removed | The published Irish designation instrument | `orchestrator/ireland_ai_act.py`, `orchestrator/compliance_checker.py` | open | — | — | — |
| `CD-007` | What are the approved processor and subprocessor list, hosting locations, and international-transfer mechanism for the pilot, and is a DPIA required? | The pilot has no approved vendor or transfer position; transfers are asserted nowhere with a mechanism | Vendor contracts; hosting configuration; data flows | `legal/PROCESSOR-TRANSFER-REGISTER.md`, `legal/ART-30-RECORD.md`, `legal/DPIA-ASSESSMENT.md`, `legal/BREACH-NOTIFICATION-PROCEDURE.md` | open | — | — | — |
| `CD-008` | Is a GDPR Art 35 DPIA required for the pilot and for the objection-copilot use case, and if so what does it conclude? | The repo asserts neither a requirement nor an exemption | `legal/DPIA-ASSESSMENT.md`; data flows; the pilot scope | `legal/DPIA-ASSESSMENT.md`, `playbooks/PRIVACY-NOTICE-DRAFT.md` | open | — | — | — |
| `CD-009` | Is the pilot itself an AI system with EU AI Act obligations, and in which role (provider, deployer, or neither)? | The repo models conditional indicators only and never classifies | The pilot's actual function and inputs | `orchestrator/compliance_checker.py`, `legal/LIA-TEMPLATE.md` | open | — | — | — |
| `CD-010` | Are the Art 51–56 GPAI article numbers, the Art 51(2) compute presumption, and the Art 53(2) open-source conditions stated correctly, and what may be said externally? | Review found the previous mapping wrong: obligations were recorded at Art 51, transparency at Art 52, and the compute presumption at Art 55(1)(1a). All three are corrected in `legal/ai-act-excerpts.json` and in code, and none of the corrections has been read against the consolidated text | Consolidated text as amended | `orchestrator/compliance_checker.py`, `playbooks/eu-ai-act-objection-playbook/README.md`, `legal/ai-act-excerpts.json` | open | — | — | — |
| `CD-011` | Are the Art 4, 25, 26, 27, and 50 duty descriptions and their stated conditions accurate? | The playbook states the conditions; no lawyer has confirmed the wording | Consolidated text; the objection cards | `playbooks/eu-ai-act-objection-playbook/README.md`, `enablement/certification/live-drill-rubric.md` | open | — | — | — |
| `CD-012` | May the pilot terms and the pilot privacy notice be used, and with what changes? | Both are drafts; neither may be used yet | `CD-002`, `CD-003`, `CD-007`, `CD-008` | `playbooks/PILOT-TERMS-DRAFT.md`, `playbooks/PRIVACY-NOTICE-DRAFT.md` | open | — | — | — |
| `CD-013` | May any playbook move from `Draft` to `Active`, and within what scope? | No playbook is approved; the status vocabulary requires a recorded decision here | `CD-002` through `CD-012` as applicable | `playbooks/README.md` | open | — | — | — |
| `CD-014` | Does Art 99 attach the €35M/7% tier to 99(3) and the €15M/3% tier to 99(4), do the SME/start-up and SMC caps sit at 99(6) and 99(6a), and do the adjustment factors sit at 99(7)? | Review found the first two transposed, and the adjustment factors attributed to 99(6) rather than 99(7). Corrected in code, playbook, claim register and drill rubric; the correction is unconfirmed | Consolidated Art 99 | `orchestrator/compliance_checker.py` (`ART99_PARAGRAPH_MAP`), `playbooks/eu-ai-act-objection-playbook/README.md`, `playbooks/CLAIM-REGISTER.md` (CR-002, CR-003), `enablement/certification/live-drill-rubric.md` | open | — | — | — |
| `CD-015` | What does Art 4 require after its replacement by Regulation (EU) 2026/1744 Art 1 point (5), and does it mandate any specific or sufficient level of AI literacy? | Review found the repository still teaching the withdrawn "sufficient level … sized to their technical knowledge" standard. Card 7.1, the playbook, the article map and the drill rubric are corrected; the amended wording is unconfirmed | Consolidated Art 4 as replaced | `orchestrator/objection_copilot/cards.py` (7.1), `playbooks/eu-ai-act-objection-playbook/README.md`, `playbooks/CLAIM-REGISTER.md` (CR-005) | open | — | — | — |
| `CD-016` | Is the Chapter III Sections 1–3 deferral correctly stated as two limbs (2 Dec 2027 for Art 6(2)/Annex III and 2 Aug 2028 for Art 6(1)/Annex I), and does Art 111 as amended give systems placed on the market before 2 Aug 2026 until 2 Dec 2026 to meet Art 50(2)? | Card 1.1 previously stated a single unqualified date, and the Art 111 transitional and the 2 Dec 2026 start of the inserted Art 5 points were absent repo-wide. Corrected in the card; the playbook and claim register still need the same correction confirmed | Consolidated Arts 111, 113 as amended; the inserted Art 5 points | `orchestrator/objection_copilot/cards.py` (1.1), `playbooks/eu-ai-act-objection-playbook/README.md`, `playbooks/CLAIM-REGISTER.md` (CR-001) | open | — | — | — |
| `CD-017` | Are the annex and chapter references for GPAI models with systemic risk correct — Annex XI technical documentation, Annex XII downstream information, Annex XIII systemic-risk criteria, Chapter V Section 3? | Review found card 10.1's `verified` locator named Annex XI as the classification annex, Chapter V Section 2, and omitted Art 53(1)(d). Corrected; unconfirmed | Consolidated Annexes XI–XIII | `orchestrator/objection_copilot/cards.py` (10.1), `legal/ai-act-excerpts.json` | open | — | — | — |

## Decided

*(No decisions recorded. This section stays empty until a qualified lawyer completes a row above and moves it here. An empty section is the correct state of this repository today: no lawyer has been engaged and no legal position has been approved.)*
