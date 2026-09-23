# Rollout Plan for Sales Teams

> **What this is:** a template rollout plan for a sales team adopting the assets in this repo. It describes how *you* would roll these playbooks out — it is **not** a record of a rollout that happened, and it is not a claim of any adoption, certification, or revenue outcome. This repo is a reference implementation (see [Status & Limits](README.md#status--limits)); the numbers and targets below are suggested baselines to tune during your own pilot, not proven results.

## Scope

What a rep actually uses from this repo:

| Asset | Path | Used for |
|-------|------|----------|
| Ireland AE Outbound Sequence | [playbooks/ireland-ae-outbound-sequence.md](playbooks/ireland-ae-outbound-sequence.md) | 30-day multi-channel outreach into the Ireland AI market, with the GDPR/ePrivacy rules reps must follow before Day 1 |
| Sequence step list (machine-readable) | [sequences/ireland-ae-30day.yaml](sequences/ireland-ae-30day.yaml) | Loading the same sequence into your sequencer/CRM tooling |
| The 25-Dial Call Block | [playbooks/call-block.md](playbooks/call-block.md) | One fixed morning calling block: permission-based opener, gatekeeper script, voicemails, CRM logging cadence |
| EU AI Act Objection Playbook | [playbooks/eu-ai-act-objection-playbook/README.md](playbooks/eu-ai-act-objection-playbook/README.md) | Responding to EU AI Act compliance objections using MEDDPICC hooks |
| Playbook index | [playbooks/README.md](playbooks/README.md) | Canonical list of playbooks, types, and status |
| Enablement package | [enablement/README.md](enablement/README.md) | Per-role views, the 30-60-90 ramp, and the certification layer built on top of the playbooks |

## Phase 0 — Prerequisites (before any rep touches a prospect)

1. **Fork and adapt.** The playbooks are written for a specific offering and market (AI sales workflows, Ireland/EU). Fork the repo and rewrite triggers, tiers, and templates for your offering before rolling out.
2. **Compliance sign-off.** The [Lawful Basis & Privacy](playbooks/ireland-ae-outbound-sequence.md#lawful-basis--privacy) section documents the GDPR Art 6(1)(f) position, Art 14 notice, and ePrivacy/PECR soft opt-in rules. Have your own counsel review them for your jurisdiction and offering before launch — the playbooks are sales enablement, not legal advice.
3. **Suppression list infrastructure.** Every playbook assumes a suppression list checked before every send and dial, with opt-outs added within 24 hours. Set this up in your CRM (see the [suppression list section](playbooks/ireland-ae-outbound-sequence.md#suppression-list-mandatory)) — rolling out without it is a compliance failure, not a shortcut.
4. **CRM logging fields.** The call block and sequence assume per-touch outcome codes and touch counts. Confirm your CRM or sequencer can capture them before the pilot starts.

## Phase 1 — Pilot

**Cohort:** 3 reps, 2 weeks. One rep acts as pilot lead (typically the most senior) and reports findings back to whoever owns the rollout decision.

**What the pilot reps use:**

- [Ireland AE Outbound Sequence](playbooks/ireland-ae-outbound-sequence.md) (plus [sequences/ireland-ae-30day.yaml](sequences/ireland-ae-30day.yaml) if they run it through a sequencer) — the core motion for the whole pilot
- [The 25-Dial Call Block](playbooks/call-block.md) — 3 mornings per week (Tuesday–Thursday preferred, per the playbook's window guidance)
- [EU AI Act Objection Playbook](playbooks/eu-ai-act-objection-playbook/README.md) — used in objection drills and whenever a compliance objection lands in a live call or thread

**Week 1 — setup and first touches:**

| Days | Activity |
|------|----------|
| 0–1 | Compliance orientation, suppression list created, CRM fields configured |
| 2–3 | Account mapping per the sequence's Day 1–2 steps (50 accounts, Tiers 1–3) |
| 4–5 | Template adaptation finished; first connection requests and emails sent under the sequence's rules |

**Week 2 — full execution:**

| Days | Activity |
|------|----------|
| 6–8 | Full sequence execution + call block on 3 mornings; 30-second log after every dial |
| 9–10 | Objection drills against the EU AI Act playbook's top 5 objections; pilot debrief |

**Pilot exit criteria (go/no-go):** decide in advance and measure with the metrics in Phase 3. Suggested bar: all 3 reps complete the sequence's Week 1 steps, CRM capture completeness ≥ 90%, and the debrief produces a concrete list of playbook edits. A failed pilot is a valid outcome — the finding is "these assets need adaptation for our market," not "the reps failed."

## Phase 2 — Training plan

Five sessions, each mapped to repo assets. Total ramp investment: roughly 6 hours of training across 2 weeks, then the 30-60-90 ramp below.

| Session | Length | Repo asset used | Outcome |
|---------|--------|-----------------|---------|
| 1. Repo & compliance orientation | 60 min | [Ireland AE Outbound Sequence](playbooks/ireland-ae-outbound-sequence.md) — Lawful Basis & Privacy section; [README](README.md) | Rep can state the lawful basis, the Art 14 notice requirements, and the suppression-list rule from memory |
| 2. Outbound sequence mechanics | 60 min | [Ireland AE Outbound Sequence](playbooks/ireland-ae-outbound-sequence.md) + [sequences/ireland-ae-30day.yaml](sequences/ireland-ae-30day.yaml) | Rep has adapted the account tiers and templates to their territory |
| 3. Call block live drill | 60 min | [The 25-Dial Call Block](playbooks/call-block.md) | Rep has run the opener, gatekeeper script, and voicemails in a role-play, and logged outcomes in the CRM |
| 4. Objection handling with MEDDPICC | 90 min | [EU AI Act Objection Playbook](playbooks/eu-ai-act-objection-playbook/README.md) | Rep can deliver the top 5 objection responses and identify the MEDDPICC moment each one creates |
| 5. CRM capture & import | 45 min | [The 25-Dial Call Block](playbooks/call-block.md) logging cadence; [Outbound Import Guide](playbooks/outbound-import.md) | Rep knows the outcome codes, the 30-second log cap, and how imports map to your sequencer/CRM |

**Enablement assets.** The training wrappers live in [enablement/](enablement/README.md) — an index, role views, the 30-60-90 ramp, and the certification layer built on top of the playbooks:

| Enablement asset | Path | What it is |
|------------------|------|------------|
| Enablement index | [enablement/README.md](enablement/README.md) | Role-based navigation and asset index |
| Role views | [roles/ae.md](enablement/roles/ae.md), [roles/sdr.md](enablement/roles/sdr.md), [roles/csm.md](enablement/roles/csm.md) | Per-role view of which playbook sections matter and when to use each |
| 30-60-90 ramp | [ramp/30-60-90.md](enablement/ramp/30-60-90.md) | Per-stage competencies mapped to repo assets |
| Certification quiz | [certification/quiz.md](enablement/certification/quiz.md) | 5-question comprehension quiz per role, with answer key |
| Manager sign-off | [certification/sign-off.md](enablement/certification/sign-off.md) | Manager-driven certification checklist |

Run each session against your role's view in `enablement/roles/` — the role views map which playbook sections matter per stage — and track progress against the [ramp plan](enablement/ramp/30-60-90.md). Adapt the role views to your offering during Phase 2 before using them with your team.

**30-60-90 ramp (suggested):** per-stage competencies are mapped to repo assets in [enablement/ramp/30-60-90.md](enablement/ramp/30-60-90.md); the summary:

| Stage | Expectation |
|-------|-------------|
| Day 30 | Certified (quiz passed); running the sequence and the call block unsupervised; CRM capture completeness ≥ 90% |
| Day 60 | Full territory coverage under the sequence; objection handling without escalating to the pilot lead; completeness ≥ 95% |
| Day 90 | Feeding playbook edits back (via the [contribution process](CONTRIBUTING.md)); mentoring the next rep through Sessions 1–5 |

**Certification.** Two steps: pass the role's section of the [certification quiz](enablement/certification/quiz.md) (5 questions per role, answer key included), then complete the manager sign-off checklist in [certification/sign-off.md](enablement/certification/sign-off.md). Suggested additions for your team: pass mark 80%, one retake after a coaching session, and a third attempt only after re-running Sessions 1–3 with the pilot lead. Certification is a rollout-administration process for your team — nothing in the enablement package is auto-enforced, and this repo makes no claim about who is or isn't certified.

## Phase 3 — Adoption metrics

Three metrics, with measurement instructions. Track them weekly during the pilot, monthly after. All three are measurable from CRM/sequencer logs — none require a new tooling investment.

| Metric | Definition | Suggested target | How to measure |
|--------|------------|------------------|----------------|
| % reps certified | Reps who passed their role's section of the certification quiz and completed the manager sign-off | 100% within 30 days of joining | `(certified reps ÷ total reps in scope) × 100`; a rep counts as certified once they pass their role's section of [certification/quiz.md](enablement/certification/quiz.md) and the manager sign-off in [certification/sign-off.md](enablement/certification/sign-off.md) is complete |
| Weekly active playbook use | % of reps who executed at least one playbook step in a given week — a sequence send, a call-block dial, or a logged objection | ≥ 80% once the team is ramped | From CRM/sequencer activity logs: `(reps with ≥ 1 logged playbook activity in the week ÷ total reps in scope) × 100`. Exclude reps on approved leave; a rep reading a playbook without executing does not count |
| CRM capture completeness | % of outbound touches with a logged outcome code | ≥ 95% | Per rep, per week: `(touches with an outcome code ÷ (emails/LinkedIn sends + dials) ) × 100`. The call block's 30-second log rule exists to make this achievable; if completeness drops below target, the logging cadence — not the metric — is what needs fixing |

Caveats, stated plainly: these are measurement instructions, not benchmarks. Nothing in this repo establishes that a team hit these targets. If your pilot produces different numbers, tune the targets to your pilot's actuals and say so in your own rollout notes.

## Content review cadence

**Quarterly.** Every playbook gets a quarterly review by a named owner. The [playbooks/README.md](playbooks/README.md) index is the canonical list — record owners there (add an Owner column or a review-log row per playbook). Suggested ownership split for the current set:

| Playbook | Suggested owner | Quarterly review focus |
|----------|-----------------|------------------------|
| Ireland AE Outbound Sequence | Outbound/RevOps lead | GDPR/ePrivacy rules still match your targeting; [sequences/ireland-ae-30day.yaml](sequences/ireland-ae-30day.yaml) still in sync (the playbook is its source of truth) |
| The 25-Dial Call Block | Outbound/RevOps lead (companion to the Ireland sequence) | Connect-rate expectations, gatekeeper and voicemail scripts, CRM logging cadence |
| EU AI Act Objection Playbook | AE owner + a legal/compliance reviewer | Regulation as-of dates (EUR-Lex 32024/1689 as amended by 32026R1744) and phased deadlines; refresh responses via the multi-agent swarm in `orchestrator/` if the regulation moves |

Reviews of playbook changes follow the two-reviewer model in [CONTRIBUTING.md](CONTRIBUTING.md) (content reviewer + domain reviewer). A regulation change is a trigger for an out-of-cycle review of the EU AI Act playbook, not a reason to wait for the quarter.
