# Article 30 Record of Processing Activities — DRAFT

> **DRAFT — requires qualified counsel. Not legal advice. This is an empty record structure, not a completed Article 30 record.** It contains no controller identity, no confirmed processing purposes, and no conclusion. Do not publish it, and do not describe the pilot or the outbound motion as having a completed record until counsel has reviewed it (`CD-007`).

**What this must become.** A record per processing purpose, containing at minimum: controller identity and contact details; purposes of the processing; a description of the categories of data subjects and personal data; recipients or categories of recipients; third-country transfers and the safeguard; and the envisaged retention periods or criteria. Whether each item above is required in this form, and whether additional items are required for this controller, is counsel's determination.

**Rule for this file:** one row block per *purpose*, never per table. Two purposes that share a data subject but differ in legal basis or retention are two records.

---

## 1. Document control

| Field | Value |
|-------|-------|
| Status | DRAFT — no records completed |
| Controller | `[PLACEHOLDER — legal name; see CD-002]` |
| Controller address | `[PLACEHOLDER]` |
| Privacy contact | `[PLACEHOLDER]` |
| DPO | `[PLACEHOLDER — not appointed]` |
| Owner | Ratin Sharma (repo owner) |
| Counsel reviewer | `[PLACEHOLDER — no lawyer engaged yet]` |
| Created | 2026-09-27 |
| Review by | 2026-12-27 |
| Re-run triggers | a new purpose, a new data category, a new recipient, a new transfer, a retention change |

## 2. Record R-01 — proposed B2B prospecting (outbound motion)

> From `playbooks/ireland-ae-outbound-sequence.md`. **Proposed, not approved.** Do not start processing on the basis of this row.

| Required item | Value |
|---------------|-------|
| Purpose of the processing | `[COMPLETE — "B2B prospecting of relevant sales leaders" is the proposed purpose; state it precisely and state whether it differs by account tier]` |
| Lawful basis | `[PLACEHOLDER — Art 6(1)(f) is PROPOSED and unapproved; see CD-003. Do not record it as the basis.]` |
| Controller identity and contact | `[PLACEHOLDER — CD-002]` |
| DPO contact | `[PLACEHOLDER — not appointed]` |
| Categories of data subjects | `[COMPLETE — proposed: business contacts at AI/SaaS companies with an Ireland presence]` |
| Categories of personal data | `[COMPLETE — proposed: name, business title, business email address, business phone number, company, employment trigger, data source, campaign interaction history, opt-out status]` |
| Special-category or criminal-offence data | `[PROHIBITED — the sequence must not collect it. State the control that enforces this.]` |
| Data sources | `[COMPLETE — LinkedIn public profiles, LinkedIn Sales Navigator results, Apollo.io, Hunter.io, company websites. Record which are in use and which were considered.]` |
| Recipients / categories of recipient | `[COMPLETE — include every tool vendor that receives a contact record: sequencer, CRM, email platform, dialler, calendar, suppression-list store]` |
| Third-country transfers | `[PLACEHOLDER — see PROCESSOR-TRANSFER-REGISTER.md. The mechanism for each transfer is UNVERIFIED.]` |
| Envisaged retention | `[PLACEHOLDER — 6 months from last contact is PROPOSED and unapproved. Suppression entries are retained separately to honour opt-outs; the justification and period for those are UNVERIFIED.]` |
| Security measures | `[COMPLETE — describe, do not assert; the repo has a suppression list and a per-contact source field, and nothing else verified]` |
| Automated decision-making | `[COMPLETE — is scoring (account-fit 1–5) an automated decision with legal or similarly significant effect? Counsel question.]` |
| Record status | `[PLACEHOLDER — not completed; CD-003, CD-004, CD-007 open]` |

## 3. Record R-02 — private pilot (Objection Copilot)

> From `templates/legal/PRIVACY-NOTICE-DRAFT.md` and `templates/legal/PILOT-TERMS-DRAFT.md`. **Draft. Do not collect pilot personal data on the basis of this row.**

| Required item | Value |
|---------------|-------|
| Purpose of the processing | `[COMPLETE — the notice states the pilot evaluates whether a source-backed objection workflow helps AEs prepare for EU AI Act objections. State whether each processing purpose (account administration, objection processing, security, feedback, optional analytics) is a separate purpose.]` |
| Lawful basis | `[PLACEHOLDER — unapproved. The notice says the final notice must state the basis for each purpose; it does not state one.]` |
| Controller identity and contact | `[PLACEHOLDER — the notice names the pilot controller by name only, with the legal name and address to be inserted]` |
| DPO contact | `[PLACEHOLDER]` |
| Categories of data subjects | `[COMPLETE — invite-only pilot participants]` |
| Categories of personal data | `[COMPLETE — pilot email and authentication events; objection text entered by the AE; limited deal context entered by the AE; generated response metadata and feedback; technical security and performance events]` |
| Prohibited inputs | `[COMPLETE — the notice prohibits customer names, email addresses, phone numbers, credentials, special-category data, and confidential customer documents. State the technical control that enforces this; a policy statement alone is not a control.]` |
| Recipients / categories of recipient | `[PLACEHOLDER — hosting, model provider, email provider, and any subprocessor; see PROCESSOR-TRANSFER-REGISTER.md]` |
| Third-country transfers | `[PLACEHOLDER — UNVERIFIED. The notice requires transfers to be documented; no mechanism is recorded anywhere in the repo.]` |
| Envisaged retention | `[PLACEHOLDER — 30 days for run and feedback records is a TECHNICAL DEFAULT, not an approved period. Backup expiry is unrecorded.]` |
| Security measures | `[COMPLETE — invite-only access, signed sessions, CSRF protection, tenant isolation, request-size limits, no public registration, no automatic outbound actions, secrets only in host secret storage. Verify each; do not copy them from the notice.]` |
| Automated decision-making | `[COMPLETE — the copilot drafts text for a human to review. Whether that is automated decision-making within the meaning of the term is a counsel question.]` |
| AI model use within the processing | `[PLACEHOLDER — see CD-009. Which model, which provider, what data is sent to it, and is it a transfer?]` |
| Record status | `[PLACEHOLDER — not completed; CD-007, CD-008, CD-009 open]` |

## 4. Record R-03 — outbound call recordings (only if enabled)

> From `playbooks/call-block.md`. The call block says recording adds obligations and must not be switched on without a documented basis and retention rule. **Not enabled. This record exists so that the option is not enabled by accident.**

| Required item | Value |
|---------------|-------|
| Purpose of the processing | `[COMPLETE — state whether recordings are used for coaching, quality, dispute handling, or none]` |
| Lawful basis | `[PLACEHOLDER — counsel only]` |
| Notice to call parties | `[PLACEHOLDER — how a party is told, and when]` |
| Categories of data subjects | `[COMPLETE — prospects, gatekeepers, and anyone else on a recorded line]` |
| Categories of personal data | `[COMPLETE — voice, and any incidental personal data audible on the call]` |
| Recipients | `[COMPLETE]` |
| Third-country transfers | `[PLACEHOLDER]` |
| Envisaged retention | `[PLACEHOLDER]` |
| Record status | `[PLACEHOLDER — not applicable unless recording is enabled; CD-003, CD-007 open]` |

## 5. Completion checklist

- [ ] Every record has a named purpose (no bundled purposes)
- [ ] No record states a lawful basis that has not been decided in the counsel decision log
- [ ] Every recipient is matched to a row in [PROCESSOR-TRANSFER-REGISTER.md](PROCESSOR-TRANSFER-REGISTER.md)
- [ ] Every third-country transfer has a named mechanism, or is recorded as an open blocker
- [ ] Every retention period is justified, not copied from a technical default
- [ ] Controller identity, address, privacy contact, and DPO are filled in from business records, not guessed
- [ ] A qualified lawyer has reviewed the record and the decision is logged (`CD-007`)
