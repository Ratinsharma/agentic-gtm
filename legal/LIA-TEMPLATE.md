# Legitimate Interests Assessment (LIA) — DRAFT TEMPLATE

> **DRAFT — requires qualified counsel. Not legal advice. This template contains no conclusion and must not be used as evidence that a lawful basis exists.** The repo currently holds a *proposed* Art 6(1)(f) position, not an assessment. Completing this template does not establish a lawful basis; only a qualified lawyer can do that, and the outcome belongs in [COUNSEL-DECISION-LOG.md](COUNSEL-DECISION-LOG.md) as `CD-003`.

**Purpose of this document:** to give counsel a structured view of the proposed Ireland B2B prospecting motion so they can decide whether Art 6(1)(f) is available and whether the safeguards are proportionate.

**Not a compliance artefact.** Nothing here is a record of processing (see [ART-30-RECORD.md](ART-30-RECORD.md)), a DPIA (see [DPIA-ASSESSMENT.md](DPIA-ASSESSMENT.md)), or a channel approval (see `CD-004`).

---

## 1. Document control

| Field | Value |
|-------|-------|
| Assessment name | Ireland B2B outbound — proposed Art 6(1)(f) legitimate interests |
| Status | DRAFT — incomplete, unapproved |
| Owner | Ratin Sharma (repo owner) |
| DPO | `[PLACEHOLDER — no DPO appointed; see CD-002]` |
| Counsel reviewer | `[PLACEHOLDER — no lawyer engaged yet]` |
| Created | 2026-09-27 |
| Review by | 2026-12-27 |
| Re-run triggers | a change of targeting, channel, or data source; a new tool in the tools table; a complaint or opt-out pattern change; any regulator or counsel contact |
| Related | `playbooks/ireland-ae-outbound-sequence.md`; `CD-002`, `CD-003`, `CD-004` |

## 2. The three-part test

### 2.1 Purpose — what interest, and is it legitimate?

| Question | Answer |
|----------|--------|
| What is the interest being pursued? | `[COMPLETE — e.g. direct B2B sales outreach for an agentic sales-workflow service]` |
| Why is that interest legitimate? | `[COMPLETE — the repo asserts a commercial interest; counsel decides whether it is legitimate]` |
| Is any other party's interests at stake beyond their reasonable expectations? | `[COMPLETE]` |
| Does the purpose change based on the target segment? | `[COMPLETE — the sequence mixes Tier 1/2/3 accounts; the purpose may not be the same for each]` |
| Counsel view | `[PLACEHOLDER — CD-003]` |

### 2.2 Necessity — is the processing necessary, and are there less intrusive ways?

| Question | Answer |
|----------|--------|
| Is the processing necessary for the purpose, or could a less intrusive means achieve it? | `[COMPLETE]` |
| What data is strictly required, field by field? | `[COMPLETE — the sequence currently records name, title, company, contact, source, and campaign response]` |
| Are the identified data sources necessary? | `[COMPLETE — LinkedIn profile, LinkedIn Sales Navigator, Apollo.io, Hunter.io, company website. For each: is a cheaper or less intrusive source available?]` |
| Are the identified channels necessary? | `[COMPLETE — email, LinkedIn, phone, video, warm intros. Which are necessary for which segment?]` |
| Alternatives considered and rejected | `[COMPLETE — inbound only, content marketing, events, partner referrals, narrower ICP]` |
| Retention necessity | `[COMPLETE — the sequence proposes 6 months from last contact. Is that necessary? What is the justification?]` |
| Counsel view | `[PLACEHOLDER — CD-003]` |

> **Consistency requirement:** the data sources named here must match the Art 14 notice in `playbooks/ireland-ae-outbound-sequence.md`, the per-contact source record, and the tools table. If they diverge, the LIA is invalid until they are reconciled.

### 2.3 Balancing — what happens to the data subject, and are the safeguards proportionate?

| Factor | Assessment | Notes |
|--------|------------|-------|
| Reasonableness of expectations | `[COMPLETE]` | A senior B2B contact may or may not reasonably expect data-enrichment outreach. Counsel decides. |
| Impact on the data subject | `[COMPLETE]` | Time cost, intrusion, reputational cost of an unwanted message, exposure of a data-source trail. |
| Volume and persistence | `[COMPLETE]` | The sequence proposes 10 connection requests, 5 emails, 3 follow-ups, 2 videos per day. Is that proportionate? |
| Relationship / power imbalance | `[COMPLETE]` | Usually low for B2B, but not where a regulated or public-body recipient is involved. |
| Special category or criminal-offence data | `[COMPLETE]` | The sequence must not collect it. Confirm tooling cannot import it. |
| Vulnerable data subjects | `[COMPLETE]` | Any public-body, education, health, or emergency-service recipient requires a different assessment. |
| Source-of-data asymmetry | `[COMPLETE]` | A contact may not know a data vendor holds their details. How is that mitigated? |
| Safeguards relied on | `[COMPLETE]` | Suppression list, one-click opt-out honoured within 24 hours, person-level suppression across channels, per-contact source recording, opt-out honoured on any channel including referral asks. |
| Safeguard sufficiency | `[PLACEHOLDER — counsel]` | The repo lists the safeguards; whether they are proportionate is counsel's call. |
| Residual risk after safeguards | `[PLACEHOLDER — counsel]` | Do not fill this in from the playbook. |

## 3. Outcome

| Field | Value |
|-------|-------|
| Art 6(1)(f) available? | `[PLACEHOLDER — no conclusion recorded; this template does not answer it]` |
| Conditions of use | `[PLACEHOLDER — CD-003]` |
| Approved channels | `[PLACEHOLDER — CD-004]` |
| Approved data sources | `[PLACEHOLDER — CD-003 / CD-004]` |
| Approved retention | `[PLACEHOLDER — CD-003]` |
| Approved safeguards (minimum) | `[PLACEHOLDER — CD-003]` |
| Re-run date | `[PLACEHOLDER]` |
| Decided by | `[PLACEHOLDER — no lawyer engaged yet]` |
| Date decided | `[PLACEHOLDER]` |

**Until every field in section 3 is completed by qualified counsel, the outbound motion in `playbooks/ireland-ae-outbound-sequence.md` remains `Draft — NOT approved for live outreach` and nothing may be sent.**
