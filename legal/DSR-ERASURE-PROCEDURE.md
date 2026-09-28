# Data-Subject Request and Erasure Procedure — DRAFT

> **DRAFT — requires qualified counsel. Not legal advice. This procedure has not been adopted, staffed, or tested.** Statutory deadlines, the identity-verification standard, the exemptions, and the interaction with a suppression list are all questions for counsel. Until counsel settles them and a named owner exists, a request is acknowledged and escalated, not answered. The outcome belongs in [COUNSEL-DECISION-LOG.md](COUNSEL-DECISION-LOG.md) as `CD-002`.

**The hardest question here is the erasure/suppression interaction**, and it is deliberately left open below. A suppression entry is kept in order to honour an opt-out. Deleting a prospect record and then re-contacting them because the deletion also removed the suppression entry is a worse outcome than over-retention. Counsel decides how the two obligations are reconciled; this document does not decide it.

## 1. Document control

| Field | Value |
|-------|-------|
| Status | DRAFT — not adopted |
| Controller | `[PLACEHOLDER — CD-002]` |
| Request owner | `[PLACEHOLDER — a named person with authority to decide, not a shared inbox]` |
| Privacy contact published in the notice | `ratinsharma99@gmail.com` — **as recorded in the playbook. This is recorded as a privacy contact only. It is not a DPO designation, and treating it as one is an error the playbook already flags.** |
| DPO | `[PLACEHOLDER — not appointed]` |
| Counsel reviewer | `[PLACEHOLDER — no lawyer engaged yet]` |
| Created | 2026-09-27 |
| Review by | 2026-12-27 |
| Intake channel | `[COMPLETE — every channel that can receive a request: the privacy email, any LinkedIn message or reply, any email reply, and any verbal request on a call]` |

## 2. Intake — the only rules that apply from day one

1. **Log every request the day it arrives**, whichever channel it arrived on, in one register. A verbal "delete my data" on a call is a request.
2. **Acknowledge within `[PLACEHOLDER — counsel sets the period; do not invent one]`**, telling the requester what happens next and who owns it.
3. **Do not answer substantively from a playbook, a template, or a tool.** Route to the request owner.
4. **Do not delete anything yet.** Deleting first and assessing later destroys the ability to answer, and destroys the evidence needed to answer.
5. **Add the requester to the suppression list immediately**, independent of the outcome of the request. Whether they wanted contact to stop is not in question at intake.

## 3. Verify identity before disclosing anything

| Step | Detail |
|------|--------|
| What may be asked to verify identity | `[UNVERIFIED — counsel sets the standard. A weak standard risks disclosing data to the wrong person; an onerous standard risks breaching a deadline. This is a legal risk trade-off, not an operational preference.]` |
| What is never acceptable as sole verification | `[COMPLETE — never a request that itself reveals the data, e.g. "confirm your last four digits as we hold them"]` |
| Records of the verification | `[COMPLETE — record what was asked, what was supplied, when, and by whom]` |
| If verification fails or is impossible | `[COMPLETE — do not disclose; record the attempt; escalate to counsel. An erasure request with unverified identity is still logged.]` |

## 4. Request types

| Type | Rephrased as | Owner | Statutory deadline |
|------|--------------|-------|--------------------|
| Access | Give a copy of the personal data processed about the requester | `[PLACEHOLDER]` | `[UNVERIFIED — counsel supplies]` |
| Rectification | Correct inaccurate data; complete incomplete data | `[PLACEHOLDER]` | `[UNVERIFIED]` |
| Erasure | Delete data where a ground applies | `[PLACEHOLDER]` | `[UNVERIFIED]` |
| Restriction | Mark the data as restricted while a dispute is resolved | `[PLACEHOLDER]` | `[UNVERIFIED]` |
| Objection | Stop a processing the requester objects to — **the outbound motion is a legitimate-interests processing, so an objection is a realistic and common request here** | `[PLACEHOLDER]` | `[UNVERIFIED]` |
| Portability | Provide data in a structured, machine-readable format | `[PLACEHOLDER]` | `[UNVERIFIED — counsel confirms whether this applies to every category]` |
| Automated decision-making | Ask for human review of an automated decision | `[PLACEHOLDER]` | `[UNVERIFIED — whether the account-fit score and the copilot's drafting count is a counsel question]` |
| Withdrawal of consent | Where consent rather than legitimate interests is the basis for any channel | `[PLACEHOLDER]` | `[UNVERIFIED]` |
| Complaint | Right to complain to the supervisory authority — **the requester may complain regardless of what we do; this is not a request type we can decline** | n/a | n/a |

**A complaint is never a reason to change a position, delay a response, or treat the requester differently.** Log it, answer the substance if there is one, and let the person complain.

## 5. The erasure / suppression-list question — OPEN

| Question | Status |
|----------|--------|
| Does an erasure request require deleting the suppression entry? | `[PLACEHOLDER — CD-002. Not decided. Do not assume either way.]` |
| If the suppression entry is retained, on what basis, and for how long? | `[PLACEHOLDER — CD-002]` |
| If the suppression entry is deleted, how is the person prevented from being re-contacted? | `[PLACEHOLDER — CD-002. The repo has no answer and must not improvise one.]` |
| Does the answer differ between email, LinkedIn, phone, and the tools that hold the record (Apollo.io, Hunter.io, Sales Navigator, sequencer, CRM, Notion)? | `[PLACEHOLDER — a deletion that is not propagated to every system that holds the record is incomplete]` |
| Does the answer differ for a pilot participant under the pilot notice, where the notice states a 30-day technical default? | `[PLACEHOLDER — CD-002, CD-007]` |

**Interim rule, until counsel decides:** retain the suppression entry, record that it is retained for the opt-out purpose only, and state that in the response. Record this as an interim operating decision in the counsel decision log — an interim decision is still a decision, and it needs a reference.

## 6. Propagate to every system that holds the record

A request is not complete when the primary record is updated. Complete the inventory before responding.

| System | Data held | Action on a completed request | Owner | Verified by |
|--------|-----------|------------------------------|-------|-------------|
| Sequencer / CRM | contact record, campaign history | `[COMPLETE]` | `[PLACEHOLDER]` | `[PLACEHOLDER]` |
| Apollo.io | third-party contact record | `[COMPLETE — the controller cannot delete a vendor's copy; state this honestly in the response rather than implying otherwise]` | `[PLACEHOLDER]` | `[PLACEHOLDER]` |
| Hunter.io | verification data | `[COMPLETE]` | `[PLACEHOLDER]` | `[PLACEHOLDER]` |
| LinkedIn / Sales Navigator | platform-side data | `[COMPLETE]` | `[PLACEHOLDER]` | `[PLACEHOLDER]` |
| Suppression list (Notion or CRM field) | `do_not_contact`, channel, date | `[COMPLETE — see section 5; open]` | `[PLACEHOLDER]` | `[PLACEHOLDER]` |
| Call log / notes | objection text, disposition | `[COMPLETE]` | `[PLACEHOLDER]` | `[PLACEHOLDER]` |
| Call recordings (only if enabled) | audio | `[COMPLETE — recording is not enabled; keep this row so it is not enabled without an answer]` | `[PLACEHOLDER]` | `[PLACEHOLDER]` |
| Backups | copies in backup media | `[COMPLETE — state the backup expiry honestly; a backup that is never overwritten is a retention period]` | `[PLACEHOLDER]` | `[PLACEHOLDER]` |

## 7. Objection handling for the outbound motion

An objection to the prospecting processing is the highest-volume request this motion will generate. Decide the operating position with counsel and record it (`CD-003`):

1. On receipt, add to the suppression list — same day, person-level, across all channels.
2. Decide whether the legitimate-interests position survives the objection for that person. `[PLACEHOLDER — CD-003. The repo's LIA is unapproved, so there is no position to survive or fail.]`
3. If the processing stops for that person, stop it everywhere, including referral asks, multi-threading, and tagging. One person's objection suppresses that person, not the account.
4. Respond honestly: state what was stopped, what was retained and why, and what is held by third parties.

## 8. Record-keeping for the procedure itself

For every request, keep: intake date and channel, identity-verification record, decision and reasoning, action taken per system, response sent and its date, and the counsel reference if counsel was involved. A request register with no reasoning column is not a defence record.

## 9. Pre-launch checklist

- [ ] Request owner named, with a deputy
- [ ] One request register, used for every channel including verbal
- [ ] Statutory deadlines supplied by counsel and written into section 4
- [ ] Identity-verification standard supplied by counsel
- [ ] Erasure/suppression conflict decided and logged (`CD-002`)
- [ ] System inventory in section 6 completed and each owner named
- [ ] Objection operating position decided and logged (`CD-003`)
- [ ] Procedure reviewed by a qualified lawyer (`CD-002`)
