# DPIA Assessment — DRAFT

> **DRAFT — requires qualified counsel. This is not legal advice. This document reaches no conclusion either way on whether a DPIA applies.** It records the screening questions and a blank assessment. Only a qualified lawyer, with the actual data flows, can answer the screening question. The outcome belongs in [COUNSEL-DECISION-LOG.md](COUNSEL-DECISION-LOG.md) as `CD-008`.

**Scope note.** The repo makes two distinct claims that a DPIA may touch, and neither has been assessed:

1. the **private pilot** of the Objection Copilot (`templates/legal/PRIVACY-NOTICE-DRAFT.md`, `templates/legal/PILOT-TERMS-DRAFT.md`); and
2. the **Ireland B2B outbound motion** (`playbooks/ireland-ae-outbound-sequence.md`), where a DPIA is referenced in the objection playbook as something a DPO "can consider" and where the claim is expressly conditional — "run a DPIA where GDPR requires one".

Do not read either reference as an assertion that a DPIA applies, or that it does not.

---

## 1. Document control

| Field | Value |
|-------|-------|
| Assessment name | `[COMPLETE — e.g. "Private pilot — Objection Copilot"]` |
| Status | DRAFT — screening not performed |
| Owner | Ratin Sharma (repo owner) |
| DPO | `[PLACEHOLDER — no DPO appointed; see CD-002]` |
| Counsel reviewer | `[PLACEHOLDER — no lawyer engaged yet]` |
| Created | 2026-09-27 |
| Review by | 2026-12-27 |
| Re-run triggers | a new data category, a new processor or hosting location, a change in the AI model's provider, a new use case, a data-subject complaint, a regulator contact |
| Related | `CD-007`, `CD-008`, `CD-009`; [ART-30-RECORD.md](ART-30-RECORD.md); [PROCESSOR-TRANSFER-REGISTER.md](PROCESSOR-TRANSFER-REGISTER.md) |

## 2. Art 35(1) screening — does a DPIA apply?

Answer each question. A "yes" to any of the first four, or two or more "yes" answers overall, is the usual trigger to involve the DPO — but **the decision is counsel's, and "no" here does not authorise the processing either.**

| # | Screening question | Answer | Evidence / note |
|---|--------------------|--------|-----------------|
| 1 | Does the processing use systematic and extensive profiling, or produce predictions about a person? | `[yes / no / unclear]` | `[COMPLETE]` |
| 2 | Does it process data on a large scale? | `[yes / no / unclear]` | `[COMPLETE]` |
| 3 | Does it process special-category or criminal-offence data? | `[yes / no / unclear]` | `[COMPLETE — the pilot notice prohibits entering it; confirm tooling enforces this, do not assume]` |
| 4 | Does it involve systematic monitoring of a publicly accessible area? | `[yes / no / unclear]` | `[COMPLETE]` |
| 5 | Does the processing itself use an AI system or model that produces content about people? | `[yes / no / unclear]` | `[COMPLETE — the pilot's objection copilot drafts text from operator input; whether that is a processing activity in its own right is a counsel question, CD-009]` |
| 6 | Does it involve data processed on a large scale and combined with new technologies? | `[yes / no / unclear]` | `[COMPLETE]` |
| 7 | Does it match a use case listed by the Irish supervisory authority? | `[yes / no / unclear]` | `[PLACEHOLDER — the list must be checked against the Data Protection Commission's current published list; the repo does not know it and must not guess]` |
| 8 | Does it involve data from an external source the data subject was not expecting? | `[yes / no / unclear]` | `[COMPLETE — relevant to the outbound motion: data sourced from Apollo.io, Hunter.io, LinkedIn Sales Navigator, and company websites]` |
| 9 | Are the purposes compatible with the original expectations of the individuals? | `[yes / no / unclear]` | `[COMPLETE]` |
| 10 | Is the data used for new purposes not originally collected? | `[yes / no / unclear]` | `[COMPLETE]` |

**Screening outcome:** `[PLACEHOLDER — to be determined by counsel; this template does not answer the screening question]`
**Counsel decision ref:** `[PLACEHOLDER — CD-008]`

## 3. Full assessment skeleton (complete only if required)

### 3.1 Systematic description of the processing

| Item | Content |
|------|---------|
| Purpose of the processing | `[COMPLETE]` |
| Legitimate interest or other basis | `[COMPLETE — for the outbound motion see LIA-TEMPLATE.md; for the pilot see CD-003]` |
| Categories of data subjects | `[COMPLETE]` |
| Categories of personal data | `[COMPLETE]` |
| Recipients and processors | `[COMPLETE — cross-reference PROCESSOR-TRANSFER-REGISTER.md]` |
| Third-country transfers | `[COMPLETE — cross-reference the register; the mechanism is UNVERIFIED]` |
| Retention periods | `[COMPLETE]` |
| How the AI model is used in the processing | `[COMPLETE]` |
| Data flows | `[COMPLETE — describe the actual path, not the intended one]` |

### 3.2 Necessity and proportionality

| Question | Assessment |
|----------|------------|
| Are the purposes necessary and legitimate? | `[COMPLETE]` |
| Is the data collected minimised? | `[COMPLETE]` |
| Are retention periods justified? | `[COMPLETE]` |
| Is the data accurate and kept up to date? | `[COMPLETE]` |
| Are appropriate security measures in place? | `[COMPLETE — the pilot notice describes invite-only access, signed sessions, CSRF protection, tenant isolation, request-size limits, and no public registration; verify each, do not rely on the description]` |

### 3.3 Risks to the data subject

| Risk | Likelihood | Severity | Mitigation | Residual risk | Owner |
|------|------------|----------|------------|---------------|-------|
| `[COMPLETE]` | | | | | |
| `[COMPLETE]` | | | | | |

### 3.4 Consultation

| Party | Consulted? | Date | Outcome |
|-------|-----------|------|---------|
| Data Protection Officer | `[PLACEHOLDER — no DPO appointed]` | | |
| Information security | | | |
| Data subjects / representatives | `[COMPLETE — is consultation required or appropriate here?]` | | |
| Counsel | | | |

### 3.5 Outcome

| Field | Value |
|-------|-------|
| Risks adequately addressed? | `[PLACEHOLDER — no conclusion recorded]` |
| Residual high risk remaining? | `[PLACEHOLDER]` |
| If yes: prior consultation with the supervisory authority needed? | `[PLACEHOLDER — counsel only]` |
| Approved mitigations | `[PLACEHOLDER]` |
| Review date | `[PLACEHOLDER]` |
| Decided by | `[PLACEHOLDER — no lawyer engaged yet]` |
| Date decided | `[PLACEHOLDER]` |
