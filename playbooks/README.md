# Playbooks

Sales playbooks in this repo — real scenarios, agent architectures, prompts, and measurable outcomes.

**Nothing in this directory is legal advice or legal approval.** Every playbook and draft below requires qualified counsel review before it is used with a customer, and no document here has been approved by a lawyer. Drafts are indexed explicitly so that nothing in this directory can be mistaken for an approved, send-ready asset.

## Index

| Playbook / document | Type | Status | Notes |
|----------|------|--------|-------|
| [EU AI Act Objection Playbook](eu-ai-act-objection-playbook/README.md) | Objection handling — compliance | Draft — pending counsel | 15 objections across 10 categories × MEDDPICC; multi-agent research system for updates; regulation as-of dated (EUR-Lex 32024/1689 as amended by 32026R1744); sales enablement, not legal advice; `counsel_status: pending` on every card |
| [Ireland AE Outbound Sequence](ireland-ae-outbound-sequence.md) | Outbound sequence | **Draft — NOT approved for live outreach** | 30-day multi-channel structure for the Ireland AI market; proposed GDPR Art 6(1)(f) LIA, Art 14 notice, Irish S.I. 336/2011 Reg 13 channel gate, suppression list. Every legal input is a placeholder pending counsel. Do not send from this document |
| [The 25-Dial Call Block](call-block.md) | Calling block | Draft — pending counsel | 25-dial morning block, permission-based opener, gatekeeper script, three voicemails, phone tracks for the five EU AI Act objections, CRM logging cadence; subject to the same suppression and Art 14 rules as the sequence |
| [Claim Register](CLAIM-REGISTER.md) | Internal review aid | Live — maintained | Every legal, product, and outcome claim with status, source, as-of date, owner, review-by date, and counsel decision reference. Not approval |
| [Privacy Notice — Pilot (draft)](PRIVACY-NOTICE-DRAFT.md) | Art 13/14 notice draft | **Draft — do not publish or collect pilot personal data** | Controller placeholders, purpose, data processed, retention, security, user responsibilities. Requires qualified counsel review before any pilot data is collected |
| [Pilot Terms (draft)](PILOT-TERMS-DRAFT.md) | Terms draft | **Draft — do not use for external launch** | Invite-only pilot terms, use restrictions, escalation path. Requires qualified counsel review before any external use |
| [Playbook template](_TEMPLATE.md) | Canonical spec | Live | Front matter, MEDDPICC gates, talk tracks, objections with hooks, daily actions, Measurement table, compliance notes |
| [Outbound import guide](outbound-import.md) | Operational guide | Live | CSV/JSON handoff into a sequencer or CRM; suppression check required before any import |

New playbooks: follow [_TEMPLATE.md](_TEMPLATE.md) — the canonical playbook spec (front matter, MEDDPICC gates, talk tracks, objections with hooks, daily actions, Measurement table, compliance notes). A playbook is `Draft` until counsel has signed off on its legal inputs; `Active` requires a recorded counsel decision in [../legal/COUNSEL-DECISION-LOG.md](../legal/COUNSEL-DECISION-LOG.md) and a matching claim-register status.

## Status vocabulary

| Status | Meaning | May you send from it? |
|--------|---------|------------------------|
| `Draft — pending counsel` | Structure is complete; legal inputs are unapproved placeholders or conditional statements | No |
| `Draft — NOT approved for live outreach` | The document itself says it is not approved for live use | No |
| `Live — maintained` | Operational guidance with no legal conclusion of its own (e.g. the template, the import guide) | n/a — not an outbound asset |
| `Active` | Counsel has reviewed the legal inputs and a decision is recorded in `legal/COUNSEL-DECISION-LOG.md` | Yes, within the recorded scope |

## Legal and regulatory working papers

Counsel-facing drafts, templates, and registers live in [../legal/](../legal/README.md), not in this directory:

- [Counsel decision log](../legal/COUNSEL-DECISION-LOG.md) — where every `counsel_status` change is recorded
- [LIA template](../legal/LIA-TEMPLATE.md) — Art 6(1)(f) legitimate interests assessment
- [DPIA assessment](../legal/DPIA-ASSESSMENT.md) — Art 35 screening and assessment
- [Art 30 record](../legal/ART-30-RECORD.md) — records of processing activities
- [Processor / subprocessor and transfer register](../legal/PROCESSOR-TRANSFER-REGISTER.md)
- [Breach-notification procedure outline](../legal/BREACH-NOTIFICATION-PROCEDURE.md)
- [Data-subject request and deletion procedure](../legal/DSR-ERASURE-PROCEDURE.md)

## Moved

- **CRM integration** — no longer a playbook; lives in [../workflows/crm_sync.py](../workflows/crm_sync.py) as runnable code.
