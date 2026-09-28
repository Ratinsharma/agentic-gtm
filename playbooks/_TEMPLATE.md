# Playbook Template

> Canonical structure for every playbook in `playbooks/`. Copy this file, rename it, and fill every section in order — the sections below are fixed. [CONTRIBUTING.md](../CONTRIBUTING.md) accept criteria map to this template (see the mapping at the bottom).

---

## Front Matter

Every playbook opens with this YAML block at the very top of the file — no playbook is send-ready without it:

```yaml
---
owner: "<name> (repo owner)"
version: "1.0"
review_by: 2026-12-22
status: Draft
counsel_status: pending
---
```

| Field | Rule |
|-------|------|
| **Owner** | Accountable person — repo owner or a named delegate. Routes privacy requests where the playbook involves outbound. |
| **Version** | Bump on every material change: new objection, changed metric, compliance update. |
| **Review-by** | Quarterly from the last review date (reviewed 2026-09-22 → review by 2026-12-22). Past this date the playbook is stale: re-run the research swarm and re-verify every metric before sending from it. |
| **Status** | `Draft` / `Active` / `Superseded`. Never send from a `Draft`; a `Superseded` playbook is kept for history only. |
| **counsel_status** | `pending` / `approved`. `pending` is the default and means **no qualified lawyer has reviewed the legal inputs**. A playbook moves to `Active` only when a `CD-###` decision is recorded in [../legal/COUNSEL-DECISION-LOG.md](../legal/COUNSEL-DECISION-LOG.md) and this field is updated in the same change. Tests passing, a release shipping, or a live drill being passed are not approval. |

---

## 1. Trigger / ICP

Who this playbook is for, what starts the sequence, and who to skip.

- **ICP:** role + company profile + buying stage — specific enough to search against (e.g., "VP Sales at an Irish AI/SaaS scale-up with an inside-sales team hiring AEs")
- **Trigger events:** the observable events that start outreach (e.g., AE hiring push, funding round, EMEA expansion, regulation deadline)
- **Disqualifiers:** the explicit skip list (e.g., hyperscalers and frontier labs, no sales team, wrong geography, anyone on the suppression list)

---

## 2. Qualification Criteria (MEDDPICC Gates)

The gate an account or opportunity must pass to keep moving. One row per MEDDPICC letter.

| Gate | Question | Pass threshold | Evidence source |
|------|----------|----------------|-----------------|
| **Metrics** | What number is the prospect trying to move? | Quantified and agreed by the prospect | Discovery notes / CRM |
| **Economic Buyer** | Who signs? | Named, with an access path | CRM contact role |
| **Decision Criteria** | What will they evaluate against? | Written checklist exists | Champion's document |
| **Decision Process** | What are the steps, approvals, and dates? | Dated path to signature | Mutual action plan |
| **Identify Pain** | What breaks if nothing changes? | Cost of inaction quantified | Discovery notes |
| **Champion** | Who sells when you're not in the room? | Tested with a real ask | CRM field |
| **Competition** | Who else is being evaluated? | Named, with differentiation | CRM field |
| **Paper Process** | What approvals, signatures, security/legal review, procurement steps, and dates are required to put the use case on paper? | Named approval path with dates | Mutual action plan / CRM |

---

## 3. Talk Tracks

Permission-based scripts per channel. Every track ends with a do-not-contact-again opt-out.

- **Opener (call):** one-line permission-based opener referencing a trigger event
- **Connection request (LinkedIn, 300 chars):** trigger + value prop + opt-out
- **Cold email (150 words):** trigger + proof + Art 14 privacy notice on first contact + one-click opt-out
- **Follow-up (75 words):** one concrete example, not a pitch deck + opt-out
- **Video/Loom:** spoken or captioned opt-out line at the end

Template conventions: use `[bracketed]` placeholders for prospect-specific details and `{{sender_name}}` / `{{company}}` variables for the sender — never hardcode a personal name in a reusable template. Worked examples (filled-in versions of these tracks) may stay concrete so the finished shape is visible.

---

## 4. Objection Responses (with MEDDPICC Hooks)

Format each objection the same way — response plus the qualification move it enables:

> **Objection N: "[exact objection wording]"**
>
> **Response:** "[the talk track — verifiable claims only, opt-out where the conversation closes]"
>
> **MEDDPICC hook:** which elements this advances (e.g., Metrics + Decision Process — quantifying the cost of waiting and naming who pulls the trigger)

Rules: every claim must be verifiable; regulatory or product claims cite the specific article or capability; responses stay under 30 seconds spoken; a "no" response routes to the suppression list.

---

## 5. Daily Actions

The fixed daily cadence.

| Action | Daily target | Channel | Compliance gate |
|--------|--------------|---------|-----------------|
| [e.g., connection requests] | [number] | [LinkedIn / email / video / calls] | Suppression list checked before every send |

Every action is outbound: the Art 14 notice applies on first contact with each new stakeholder, and opt-out replies are logged within 24 hours.

---

## 6. Metrics

Every metric gets all five columns — definition, baseline, target, capture. No blank fill-ins. One canonical Measurement table per playbook.

| Metric | Definition | Baseline | Target | Capture |
|--------|------------|----------|--------|---------|
| [metric name] | [what it measures, how computed] | [day-0 value, or prior-cycle actual] | [the 30-day or quarterly number] | [CRM field name, or named manual log] |

Rules:

- **Baseline** — the "before": `0` for new activity, or the prior cycle's actual for repeat runs.
- **Target** — the "after": a number set before the cycle starts, never back-filled after the fact.
- **Capture** — a CRM field name or a named manual log; "manual" is allowed only with a named log location.
- Compliance metrics (suppression-list checks, opt-out handling within 24h) are first-class metrics, not footnotes.
- Review the table against the front-matter review-by date; update baselines with each cycle's actuals.

---

## 7. Compliance Notes (GDPR where relevant)

- **Lawful basis:** Art 6(1)(f) legitimate interests with a documented LIA — re-run it when targeting changes
- **Art 14 notice:** source of data, purposes, retention period, data-subject rights, controller identity, privacy contact, and DPO designation if appointed — on first contact
- **Suppression list:** checked before every send; opt-outs added within 24 hours, person-level across all channels
- **Irish ePrivacy / S.I. 336/2011 Reg 13 / CAN-SPAM:** where email channels or non-EU recipients are in scope

Adjust this section to the playbook's channels and jurisdictions; drop nothing that applies.

---

## Accept Criteria Mapping

[CONTRIBUTING.md](../CONTRIBUTING.md) "What We Accept" maps to this template — a playbook PR that satisfies the template satisfies the accept criteria:

| CONTRIBUTING accept criterion | Template section |
|-------------------------------|------------------|
| Real scenario | 1. Trigger / ICP + 3. Talk tracks |
| Agent architecture | Referenced `workflows/` and `research-swarm/` docs |
| Prompts | 3. Talk tracks + 4. Objection responses |
| Measurable outcome | 6. Metrics (definition + baseline + target + capture) |
