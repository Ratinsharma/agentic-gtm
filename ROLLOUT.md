# Rollout template: how a sales org could pilot this

No pilot has been run; this repository is a personal portfolio project, not a service.

> **Status:** reference implementation; not production-ready. The live external pilot is counsel-gated. This plan is for a controlled pilot, not a claim of adoption, compliance, or revenue outcome.

## Locked pilot scope

- **Cohort:** five AEs, locked for the pilot. Do not add a sixth AE or change the cohort without a documented go/no-go decision.
- **Duration:** four consecutive calendar weeks of supervised use after the prerequisites pass, matching the descriptive plan in [enablement/certification/pilot-analysis-plan.md](enablement/certification/pilot-analysis-plan.md).
- **First surface:** web app first. The pilot does not authorize the Ireland outbound sequence, cold email, LinkedIn automation, calls, or live personal-data processing.
- **Staging:** private Render staging only. No public production deployment, production SLA, or production data.
- **Controller:** the deploying organisation (controller) — placeholder. The legal name, address, privacy contact, and DPO status remain `[the deploying organisation (controller) — placeholder; NOT YET APPROVED]` until counsel confirms them.
- **Decision owner:** the deploying organisation (controller) — placeholder, with counsel approval recorded before any external pilot activity.

## Phase 0 — Counsel and privacy gate

Do not start the pilot until all items are recorded as passed:

1. Counsel approves the EU AI Act objection content and the distinction between sales enablement and legal advice.
2. Counsel approves the deploying organisation (controller) — placeholder identity, privacy notice, privacy contact, and whether a DPO is required and appointed.
3. Counsel approves the Irish outbound channel position, including S.I. 336/2011 Reg 13, GDPR Art 6(1)(f), Art 14 notice, consent records, opt-outs, retention, and suppression handling.
4. Counsel approves the data-flow and vendor-risk review for the web app and any model providers used.
5. The private staging environment has access controls, approved test data, logging, retention, incident handling, and a documented deletion path.
6. The five AEs have read the source playbooks, completed the role training, and passed a counsel-approved objection drill.

A failed gate is a no-go. Do not substitute public staging, scraped contacts, or an outbound sequence for the blocked web-app pilot.

## Phase 1 — Five-AE pilot

| Stage | Activity | Evidence |
|-------|----------|----------|
| Setup | Assign the five AEs; create private staging accounts; load only approved test data | Access list, data inventory, and counsel approval record |
| Week 1, days 1–2 | Review the 15 objections across 10 categories using stable IDs 1.1 through 10.1; practice provider/deployer handoffs | Completed drill and facilitator notes |
| Week 1, days 3–5 | Use the web app first for objection drafting, source inspection, and counsel-review routing | Per-AE activity log with no live external data |
| Weeks 2–3 | Run supervised objection sessions; capture objections, corrections, and unresolved legal questions | Session records and issue log |
| Week 4 / close | Compare usability, source quality, and handoff quality against the gates below; record a go/no-go decision | Pilot report with evidence, limitations, and counsel sign-off |

## Go/no-go gates

| Gate | Go requires | No-go trigger |
|------|-------------|--------------|
| Counsel | Written approval for the pilot scope, claims, controller, and counsel-review workflow | Any legal or privacy question remains unanswered |
| Data and channels | Approved test data only; no external contacts or outbound sends | Any real personal data, public URL, or unscoped integration |
| Staging | Private Render staging passes access, logging, retention, and deletion review | Staging is public, shared without access controls, or cannot delete test data |
| Product boundary | Web app is the first surface; outputs are marked for counsel review | Pilot depends on unapproved automated legal conclusions or customer representations |
| Pilot evidence | Five AEs complete the agreed drill and provide source-backed issue logs | Missing activity records, repeated unsupported claims, or inability to route a legal question |
| Expansion | Counsel and the deploying organisation (controller) — placeholder sign the decision to expand, change the cohort, or add a channel | Any no-go trigger, unresolved security issue, or unsupported outcome claim |

## Example pilot measures

These are example targets for the five-AE pilot, not benchmarks, production forecasts, or evidence of impact:

| Measure | Example target | Capture |
|---------|----------------|---------|
| Counsel-routed questions logged | 100% of legal questions | Issue log with timestamp and disposition |
| First-contact personal data in staging | 0 records | Data inventory and access log |
| Unsupported product or outcome claims in pilot outputs | 0 | Reviewer checklist linked to each output |
| Suppression or opt-out failures | 0 | Not applicable until counsel approves an external channel |
| AEs completing the drill | 5 of 5 | Facilitator sign-off |

## Ownership and review

- **the deploying organisation (controller) — placeholder:** owns the pilot decision, approved controller record, and go/no-go sign-off; the fields are not yet approved.
- **Counsel:** approves legal assumptions, privacy/channel rules, compliance representations, and any external contact.
- **Engineering/RevOps:** maintains private staging, access controls, logs, deletion, and issue triage.
- **AE pilot lead:** coordinates the five AEs and ensures the source playbooks, not improvised claims, drive the sessions.
- **Quarterly review:** refresh the [EU AI Act objection playbook](playbooks/eu-ai-act-objection-playbook/README.md), [Ireland outbound sequence](playbooks/ireland-ae-outbound-sequence.md), and [claim register](playbooks/CLAIM-REGISTER.md). A regulatory or channel change triggers an out-of-cycle counsel review.

## Exit conditions

The pilot ends without expansion if any gate is unresolved. A successful result means the five-AE process, evidence capture, and counsel handoff worked within the locked scope; it does not establish legal compliance, production readiness, or a deal-cycle outcome.
