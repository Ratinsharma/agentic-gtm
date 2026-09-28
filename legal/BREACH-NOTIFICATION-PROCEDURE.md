# Personal Data Breach — Assessment and Notification Procedure Outline — DRAFT

> **DRAFT — requires qualified counsel. Not legal advice. This is an outline, not a procedure that has been tested, staffed, or approved.** It does not state a notification deadline as a settled obligation, because the applicable deadline, the threshold, the content requirements, and the supervisory-authority route all depend on facts and on counsel's reading. The procedure must be reviewed, adapted, and rehearsed before the pilot accepts real personal data (`CD-007`).

**Nothing in this outline authorises a delay, a notification, or a non-notification.** Only a qualified lawyer, on the facts of a specific incident, decides whether and how to notify. The clock may already be running when the incident is discovered — see step 3.

---

## 1. Document control

| Field | Value |
|-------|-------|
| Status | DRAFT — outline only, not adopted |
| Controller | `[PLACEHOLDER — CD-002]` |
| Breach owner | `[PLACEHOLDER — must be a named person, not a team]` |
| DPO | `[PLACEHOLDER — not appointed]` |
| Counsel contact | `[PLACEHOLDER — no lawyer engaged yet]` |
| Supervisory authority contact | `[UNVERIFIED — the Irish Data Protection Commission's current breach-notification contact and channel must be confirmed from the DPC's own published guidance; do not take it from memory]` |
| Created | 2026-09-27 |
| Review by | 2026-12-27 |
| Rehearsal | `[PLACEHOLDER — a tabletop rehearsal has not been run]` |

## 2. Definitions to be settled with counsel

| Term | Question for counsel |
|------|---------------------|
| Personal data breach | `[UNVERIFIED — adopt the Regulation definition; the repo does not paraphrase it]` |
| Security incident vs. personal data breach | `[COMPLETE — not every security incident is a personal data breach; decide the internal threshold for invoking this procedure]` |
| Awareness | `[UNVERIFIED — when is the controller "aware"? This determines when a clock starts, and the repo takes no position.]` |
| Processor vs. controller notification | `[UNVERIFIED — which party notifies whom, and when]` |
| Risk to rights and freedoms | `[UNVERIFIED — state the assessment standard counsel will apply; do not invent a threshold]` |

## 3. Procedure outline

### Step 1 — Receive and record

- Anyone who suspects an incident reports it to the breach owner immediately. There is no triage-before-reporting step.
- Record: date and time reported, who reported, what was observed, systems involved, and the data categories believed affected. Record uncertainty explicitly — "unknown" is a valid entry, a guess is not.
- **Record the time of the report separately from the time the breach occurred.** They are different facts and the difference may matter.

### Step 2 — Establish whether a personal data breach occurred

- Assess against the definition counsel settles in section 2.
- If it is a security incident but not a personal data breach, record the assessment and the reasoning, notify counsel, and close — do not silently drop it.
- If it is unclear, treat it as in scope until counsel says otherwise. The cost of a wrong inclusion is a record; the cost of a wrong exclusion is an unreported breach.

### Step 3 — Establish awareness and start the clock

- **Do not wait for a complete root-cause analysis before starting the clock.**
- Record the assessed awareness time, who made that call, and on what basis. `[The applicable deadlines — supervisory authority and data subjects — are UNVERIFIED in this outline; counsel supplies them and this step is not performed until they are supplied.]`
- If awareness time is genuinely unclear, record why and escalate to counsel immediately rather than picking a convenient time.

### Step 4 — Assess risk

- Categories of data subjects, categories of data, approximate number of data subjects, approximate number of records.
- Consequences for rights and freedoms: `[COMPLETE — the assessment standard is counsel's]`.
- Special-category data involved? Credentials involved? Anything that would let an attacker impersonate a person?
- Whether the data was encrypted, pseudonymised, or otherwise protected, and whether the protection was actually effective for this data.
- Whether the breach is likely to result in risk, and whether it is likely to result in high risk — `[the standard is counsel's; do not paraphrase it here]`.

### Step 5 — Decide, with counsel

| Decision | Owner | Note |
|----------|-------|------|
| Notify the supervisory authority? | Counsel with the breach owner | Decision, reasoning, and date recorded. No default. |
| Notify data subjects? | Counsel with the breach owner | Decision, reasoning, and date recorded. No default. |
| Notify a processor's controller, or vice versa? | Counsel with the breach owner | Contractual and statutory timing UNVERIFIED. |
| Law enforcement involvement? | Counsel | `[COMPLETE — the repo has no position]` |
| Public or customer communication? | Counsel with the repo owner | Consider contractual notification obligations to pilot participants. |

**Record for every decision: what was decided, by whom, on what date, and on what facts.** A decision made after the fact must show the facts available at the time.

### Step 6 — Notification content

Content requirements are UNVERIFIED in this outline; counsel supplies the checklist. Record, at minimum, and subject to counsel's corrections:

- the nature of the breach, in plain language
- the categories and approximate numbers of data subjects and records involved
- the likely consequences
- the measures taken or proposed to address the breach and to mitigate its effects
- the contact point for follow-up
- where a data-subject notification is made, a clear and plain description of what happened, plus what the person should do

### Step 7 — Contain, remediate, and preserve

- Contain first; preserve evidence before changing system state, and record the order of operations.
- Record every action with a timestamp: what changed, who changed it, why.
- Do not delete logs that are relevant to the assessment, even if they contain personal data. Deleting evidence to reduce the data footprint is a second incident.

### Step 8 — Track to closure

- Maintain one incident record per breach, open to closure, containing steps 1 through 7.
- On closure, record the final assessment, the decisions taken, and the lessons that change this procedure.
- Feed every incident back into [DPIA-ASSESSMENT.md](DPIA-ASSESSMENT.md) and [ART-30-RECORD.md](ART-30-RECORD.md): a breach is evidence that a stated control did not hold.

## 9. Pre-launch checklist

- [ ] Breach owner named, with a deputy
- [ ] DPO appointed or the absence consciously accepted and recorded
- [ ] Counsel on call with a written engagement
- [ ] Supervisory authority contact confirmed from the authority's own published guidance
- [ ] Applicable deadlines confirmed and written into section 2
- [ ] Incident record template created
- [ ] Tabletop rehearsal run and dated
- [ ] Pilot participants told how to report a suspected incident
- [ ] This procedure reviewed by a qualified lawyer and logged (`CD-007`)
