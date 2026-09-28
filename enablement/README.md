# Enablement

How to onboard sales roles onto the playbooks in this repo. This package is the index, ramp plan, and certification layer — the playbooks themselves live in [../playbooks/README.md](../playbooks/README.md).

**Honest scope note:** this is documentation, not tooling. Nothing here is auto-enforced; the certification checklist is a manager-driven process. CSM content is thinner than AE/SDR content because the repo currently has no post-sale playbooks — gaps are marked explicitly in [roles/csm.md](roles/csm.md) rather than papered over.

## Asset Index

| Asset | What it is | Owner role(s) |
|-------|------------|---------------|
| [roles/ae.md](roles/ae.md) | AE view: which playbook sections matter, when to use each | AE |
| [roles/sdr.md](roles/sdr.md) | SDR view: outbound sequence, call block, GDPR rules, account research | SDR |
| [roles/csm.md](roles/csm.md) | CSM view: renewal/expansion angles, with explicit gaps marked | CSM |
| [ramp/30-60-90.md](ramp/30-60-90.md) | Per-stage competencies mapped to repo assets | All |
| [certification/quiz.md](certification/quiz.md) | 5-question comprehension quiz per role, with answer key | All |
| [certification/sign-off.md](certification/sign-off.md) | Manager sign-off checklist | Managers |
| [certification/live-drill-rubric.md](certification/live-drill-rubric.md) | Per-card pass/fail rubric for live objection drills. The single most load-bearing document here: it is what stops an AE quoting a retracted date or an unconfirmed citation. | AE, managers |
| [certification/pilot-analysis-plan.md](certification/pilot-analysis-plan.md) | What to measure during the pilot, and what each number does and does not prove | AE, managers |
| [PASTE-ANYWHERE.md](PASTE-ANYWHERE.md) | Paste-anywhere asset pack | All |

## Role-Based Navigation

Start with the row for your role. Every path below assumes you are reading from this `enablement/` directory.

| Role | Read first | Then | Reference during work | Certify with |
|------|-----------|------|----------------------|--------------|
| **AE** | [../playbooks/eu-ai-act-objection-playbook/README.md](../playbooks/eu-ai-act-objection-playbook/README.md) — objection library + MEDDPICC integration | [roles/ae.md](roles/ae.md) for stage-by-stage usage | [../playbooks/call-block.md](../playbooks/call-block.md) phone talk-tracks; [../playbooks/ireland-ae-outbound-sequence.md](../playbooks/ireland-ae-outbound-sequence.md) Week 3–4 | [certification/quiz.md](certification/quiz.md) (AE section) |
| **SDR** | [../playbooks/ireland-ae-outbound-sequence.md](../playbooks/ireland-ae-outbound-sequence.md) — full 30-day sequence | [../playbooks/call-block.md](../playbooks/call-block.md) — 25-dial block | [../playbooks/outbound-import.md](../playbooks/outbound-import.md) for CRM import; [roles/sdr.md](roles/sdr.md) for GDPR rules | [certification/quiz.md](certification/quiz.md) (SDR section) |
| **CSM** | [roles/csm.md](roles/csm.md) — read the gaps first | [../playbooks/eu-ai-act-objection-playbook/README.md](../playbooks/eu-ai-act-objection-playbook/README.md) Categories 7, 9 | Objection playbook as in-life conversation material | [certification/quiz.md](certification/quiz.md) (CSM section) |
| **New hire (any role)** | [ramp/30-60-90.md](ramp/30-60-90.md) | Role row above | — | [certification/sign-off.md](certification/sign-off.md) |

## Source Playbooks (what the role views are built on)

| Playbook | Status | As-of |
|----------|--------|-------|
| [EU AI Act Objection Playbook](../playbooks/eu-ai-act-objection-playbook/README.md) — 15 objections across 10 categories, mapped to MEDDPICC | Flagship | EUR-Lex 32024/1689 as amended by 32026R1744; article numbers and dates in `legal/ai-act-excerpts.json` are transcribed and **not yet confirmed by counsel** (CD-010–CD-017) |
| [Ireland AE Outbound Sequence](../playbooks/ireland-ae-outbound-sequence.md) — 30-day multi-channel outreach | Draft — counsel-gated (CD-013) | Proposed GDPR Art 6(1)(f) LIA, Art 14 notice, Irish S.I. 336/2011 Reg 13 channel gate |
| [The 25-Dial Call Block](../playbooks/call-block.md) | Draft — counsel-gated (CD-013) | Call block for the two above |
| [Outbound Import Guide](../playbooks/outbound-import.md) | Draft — counsel-gated (CD-013) | CSV/JSON handoff only — no live API integration exists in this repo yet |

## Supporting Code (read-only context for enablement)

- [../workflows/crm_sync.py](../workflows/crm_sync.py) — CRM sync code (moved out of playbooks; not a wizard, run it directly)
- [../sequences/ireland-ae-30day.yaml](../sequences/ireland-ae-30day.yaml) — machine-readable step list of the Ireland sequence
- [../research-swarm/README.md](../research-swarm/README.md) — the multi-agent research workflow that keeps the objection playbook current
- [../orchestrator/compliance_checker.py](../orchestrator/compliance_checker.py), [../orchestrator/ireland_ai_act.py](../orchestrator/ireland_ai_act.py) — compliance checking code behind the playbooks

## Maintenance

- The objection playbook's regulation as-of date is checked by the research swarm; re-run quizzes after any playbook update that changes dates or article mappings.
- Privacy contact for all outbound covered by these playbooks: ratinsharma99@gmail.com. This is a personal address and is **not** listed in the repo README; an enterprise prospect's DPO will treat a personal address as a procurement blocker, which is one of the reasons Gate 3 in [docs/READINESS.md](../docs/READINESS.md) is still open. Replace it with a role address on a corporate domain before any external pilot.
- All playbooks are sales enablement, not legal advice. That disclaimer carries through every role view and quiz answer here.
