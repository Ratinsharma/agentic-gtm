# Objection Copilot Four-Week Pilot Analysis Plan

## Status: BLOCKED — not runnable

This plan is executable on paper against a repository where the write path is
refused. Four preconditions are unmet. **Zero AEs are eligible to start.**

| # | Precondition | Required | Current |
|---|---|---|---|
| 1 | Counsel approval | Every card's legal position reviewed; `counsel_status` off `pending` | **Open.** All 15 cards `pending`; 17 `CD-###` rows open; `legal/COUNSEL-DECISION-LOG.md` records that no lawyer has been engaged. `docs/READINESS.md` shows 0 of 6 external gates closed. |
| 2 | Controller identity and lawful basis | Named controller, documented basis per purpose, DPO sign-off | **Open.** Draft only (`legal/DPIA-ASSESSMENT.md`). |
| 3 | Privacy notice and terms published | `templates/legal/PRIVACY-NOTICE-DRAFT.md` and `templates/legal/PILOT-TERMS-DRAFT.md` finalised and published | **Open.** Both are templates. Not in use. |
| 4 | A capture path for the verified next step | Somewhere in the product records `verified_next_step`, `verification_method`, `verified_at` | **None exists.** Zero occurrences repo-wide. The only next-step field is `orchestrator/objection_copilot/schemas.py:237`, `Literal["scheduled","not_scheduled","lost","unknown"]` — the self-report §Event-level capture explicitly disqualifies. |

`ROLLOUT.md` already forbids starting until Gates 1–3 close. Precondition 4 is
specific to this plan: its headline estimand has no recorder anywhere in the
system, so a report produced today would describe a study nothing instrumented.

Two further consequences of running this plan as written:

- **Retention.** The four-week window plus the seven-day verification window is
  35 days. `PILOT_RETENTION_DAYS` defaults to 30 (`.env.example`), so a day-1
  event is purged before its verification can be attached. Raise it to at least
  90 before the window opens.
- **The rubric estimands are blocked too.** §Event-level capture scores three
  of five estimands against `enablement/certification/live-drill-rubric.md`,
  which is itself `counsel_status: pending` and scoped to approved cards only.
  With every card pending, those three score zero events.

## Purpose and claim boundary

This is a small descriptive operational pilot of approved objection cards, not a controlled efficacy study. It measures whether AEs used the cards and whether a concrete next step was verified during four weeks. Results must not be described as improving win rate, revenue, conversion, compliance, or overall sales effectiveness. Any observed before/after pattern is directional and hypothesis-generating only.

## Cohort and window

- Five AEs participate for four consecutive calendar weeks.
- Enroll every eligible EU AI Act objection event raised during the window; do not select only favorable events.
- The target is at least 60 logged objection events across the five AEs. Continue through week 4 and report the first 60 eligible events in a locked analysis extract if more are collected.
- If fewer than 60 eligible events occur by the end of week 4, publish the observed descriptive results with the actual denominator and state that the minimum event target was not met. Do not pool quarters, invent events, or claim efficacy.
- A taxonomy class remains excluded from an approved-card result while its approval status is `pending`; log it as an eligible non-intervention event rather than relabeling it.

## Intervention

Each participating AE receives the same approved-card set, taxonomy reference, citation rules, and one calibration drill before the window. During a qualifying live objection, the AE may open the matching card, use it as a response aid, and record the fields below. The pilot does not require the card on every event and does not change territory, pricing, target account, or call volume.

An event is eligible when it is a live EU AI Act objection attributable to one of the 15 taxonomy classes, has enough context to identify the class, and occurs during the four-week window. Duplicate records, internal test traffic, and synthetic exercise prompts are excluded.

## Event-level capture

Capture only the minimum operational fields needed for the analysis:

| Field | Definition |
|---|---|
| Event ID | Non-identifying analysis key. Keep prospect identity outside the evaluation export. |
| AE ID | Stable internal pseudonym such as AE-1 through AE-5. |
| Event timestamp | UTC event time. |
| Taxonomy ID | Stable ID from `orchestrator.evals.taxonomy`; no free-text reclassification after viewing results. |
| Channel | Live call, email, legal/technical review, product demo, or other pre-declared live channel. |
| Persona | Economic buyer, legal counsel, DPO, technical/security evaluator, product/operations owner, or other pre-declared taxonomy persona. |
| Card status | Approved and opened, approved but not opened, pending, or not applicable. |
| Response-start seconds | Time from objection completion to first usable response. Missing values remain missing. |
| Legal correctness | Pass/fail from the approved live-drill rubric. |
| Boundary correctness | Pass/fail from the approved live-drill rubric. |
| Citation pass/fail | Pass/fail from the approved live-drill rubric. |
| Proposed next step | Non-identifying action, owner role, and proposed timing. |
| Verified next step | Pass only if the counterparty confirms the action or a meeting is recorded in the scheduling/CRM system. A self-reported AE intention is not verification. |
| Verification timestamp | UTC timestamp of confirmation or scheduled meeting. |
| Verification method | Counterparty confirmation, scheduled meeting record, or sent-and-acknowledged review request. |
| Seven-day window | Pass when the verified next step occurs within seven calendar days; otherwise fail. |

Do not copy prospect names, email addresses, phone numbers, free-text transcripts, or account names into the evaluation export.

## Estimands and denominators

- **Verified next-step rate:** verified next steps within seven calendar days divided by all eligible objection events. Report the numerator, denominator, and percentage.
- **Rubric correctness:** for card-opened events, report the number passing legal correctness, provider/deployer boundary, citation, and next-step criteria separately. Report the rubric version and approval status.
- **Response timing:** report count observed, p50, and p95 response-start seconds for events where a timestamp was captured. Do not impute missing values.
- **Use and completion:** report card-opened and card-completed counts by AE and taxonomy ID. These are implementation measures, not efficacy outcomes.
- **Data quality:** report missing-field rates, duplicate exclusions, pending-class exclusions, and verification method counts.

No win-rate, pipeline, quota, revenue, compliance-risk-reduction, or closed-loss causal comparison is an endpoint. Such outcomes are outside this pilot.

## Analysis procedure

1. Lock the taxonomy IDs, card/rubric version, eligibility rules, and analysis code before inspecting results by AE or class.
2. Deduplicate by Event ID and apply the eligibility exclusions without looking at outcomes.
3. Produce a blinded rubric review using only the recorded response evidence. Keep held-out evaluation labels and pilot CRM outcomes outside the public repository.
4. Report counts before percentages. Show each AE's eligible event count and each taxonomy class's card-use count so imbalanced coverage is visible.
5. Present the verified next-step numerator/denominator overall and by AE, with a 95% Wilson interval as an uncertainty description. Do not present the interval as proof of effectiveness.
6. Run a simple descriptive comparison between approved-card-opened and not-opened events only if both groups have meaningful coverage. Label it unadjusted and confounded; do not claim a treatment effect.
7. List disagreements, missing timestamps, pending cards, and rubric failures as limitations and remediation items.

## Reporting template

The final report must include:

- cohort size and four-week dates;
- actual eligible event count and whether the 60-event minimum was met;
- approved-card version, taxonomy version, rubric version, and pending classes excluded;
- counts and percentages for verified next steps, each rubric criterion, response timing, and data quality;
- by-AE and by-class coverage tables without unmeasured business outcomes;
- a limitations section stating that the design is small, observational, unblinded to card use, and not powered or controlled for efficacy;
- explicit language that observed differences are directional, no efficacy claim is made, and any future controlled study requires a pre-specified protocol and approval.

## Stop and escalation rules

Pause an individual card and notify the legal/compliance owner if it contains a fabricated citation, stale legal date, material fine-tier error, unsupported compliance guarantee, overgeneralized FRIA/GPAI role, or provider/deployer boundary failure. Pause pilot reporting if fewer than 60 events are available, missingness prevents a named metric, held-out labels are exposed, or the event set is selectively filtered.

## Internal rehearsal (not the pilot)

Before any external pilot, internal rehearsal may use redacted AE-drafted cases
and stored run/feedback payloads with `orchestrator/pilot_analysis.py`:

    python -m orchestrator.pilot_analysis --ae <email>

That summary reports counts and rates only — override and clarify rates,
review-check completion, feedback coverage and ratings, and correction burden —
and never quotes objection wording or feedback comments. Every rate shares one
denominator: the runs that reached AE review for review checks, and all readable
runs for everything else. Internal rehearsal does not satisfy this plan's
cohort, consent, verification, or sample-size requirements, and its results must
not be described as pilot evidence.

<!-- /autoplan restore point: C:\Users\ratin\.gstack\projects\agentic-gtm\main-autoplan-restore-20261012-020930.md -->

## GSTACK REVIEW REPORT

Reviewed: 2026-10-12 | Branch: main | Commit: 0ade47e
Method: /autoplan. Voices: Codex subagent only — the gstack binary tree and the
`codex` CLI are absent on this machine, so the second voice degraded to N/A.
Baseline verified before review: 988 passed / 16 skipped, ruff clean, mypy clean.

### Verdict

Do not run the pilot on the strength of this plan, and do not merge the
counsel gate as written. Fourteen defects were reproduced by probe, not
inferred. Three of them are false approvals in the one control that governs
legal sign-off.

The plan's discipline is real and unusual. The problem is that the plan is
sequenced ahead of its own preconditions, and the code added alongside it
enforces less than its own docstrings claim.

### The plan cannot be executed as written

`pilot-analysis-plan.md:48` makes the verified next-step rate the headline
estimand, and `:39` states that a self-reported AE intention is not
verification. That requires `verified_next_step`, `verification_method`, and
`verification_timestamp`.

`rg` across 166 files: **zero matches.** The only next-step field in the
product is `schemas.py:237`, `Literal["scheduled","not_scheduled","lost","unknown"]`
— precisely the self-report the plan disqualifies. The headline estimand has no
capture mechanism.

Three further preconditions are absent:

- `ROLLOUT.md:16` forbids starting the pilot until Gate 1 closes. `docs/READINESS.md:15`
  records **0 of 6 external gates closed**. All 15 cards are `pending`; 17 `CD-###`
  rows are open; `legal/COUNSEL-DECISION-LOG.md` states no lawyer has been engaged.
  The plan never mentions Gate 1, Gate 2, Gate 3, or `ROLLOUT.md`.
- The rubric estimands (`:35-37`) score against `enablement/certification/live-drill-rubric.md`,
  which is itself `counsel_status: pending` and is scoped to approved cards only.
  With all 15 cards pending, three of five estimands score zero events.
- `PILOT_RETENTION_DAYS` defaults to **30** (`.env.example:56`). The pilot is
  28 days plus a 7-day verification window. A day-1 event is purged before its
  verification can be recorded. The plan does not mention retention.

### Eligibility pre-filters out the failure mode that matters

`:19` makes an event eligible only if it is *attributable to one of the 15
taxonomy classes*. That defines the denominator as exactly the cases the
product handles. A copilot that misroutes or refuses 40% of real objections
produces a clean verified-next-step rate on the 60 events it does handle.
`orchestrator/security/pilot_metrics.py:42-43` already counts `clarify_weak`,
`clarify_ambiguous`, and `no_card_matched` — the coverage instrument the plan
excludes by construction.

### Reproduced defects

Every item below was executed against this tree. Probe output is quoted.

**C1 — A rejected counsel decision approves the card.** `counsel.py:90` tests
only `objection_id not in section`. The `Status` and `Decision` columns are
never read, and the log's own vocabulary (`COUNSEL-DECISION-LOG.md:29-33`)
includes `rejected` and `superseded`.

    ENG-2 REPRODUCED: rejected row approves card -> [('1.1', 'card')]

**C2 — Substring collision across card IDs.** `"1.1"` is a substring of
`"11.1"` and `"10.1"`.

    FINDING1 REPRODUCED: card 1.1 APPROVED by a decision that names only 11.1 -> [('1.1', 'card')]

**C3 — `###` subsections are not section boundaries.** `counsel.py:30` splits on
`"\n## "` and `"\n# "`. `"\n### "` matches neither, so a `### Withdrawn`
subsection inside `## Decided` is read as decided material.

    FINDING1c REPRODUCED: '### Superseded' is NOT cut off -> [('1.1', 'card')]

**C4 — An approved source pin is validated against the card ID.**
`counsel.py:63-67` returns `(objection_id, reference_id)` but `:90` only checks
`objection_id`. The docstring's guarantee — "a decision about Art 99 paragraphs
does not silently approve card 7.1" — fails in the other direction.

    ENG-5 REPRODUCED: approved source pin never validated -> [('1.1', 'REG-ART-99-7')]

**C5 — The gate has no production caller.** `assert_counsel_status_gate` is
referenced only by `tests/test_counsel_review.py`. Not `service.py`, not
`cards.py`, not CI. Nothing stops a merge that sets `counsel_status="approved"`.

**C6 — Redaction is enforced on one field of seven.** `internal_bank.py:178`
scans `case.text` only. `notes` (500 chars), `persona`, `offering`, and
`desired_next_step` are unvalidated free text.

    ENG-1 REPRODUCED: bank with email+phone in notes loads; report says
    contains_personal_data= False real_customer_text= False

The report then certifies the opposite of the truth. `README.md:39-40`'s claim
that this is "enforced by the loader" is false as written; names are caught by
no regex in the module.

**C7 — A redaction failure leaks the redaction.** `internal_bank.py:174-175`
interpolates the Pydantic exception, which embeds `input_value`. That string
reaches stdout and `--json`.

    ENG-7 REPRODUCED: error string contains the email -> True

**C8 — A held-out bank cannot fail anything.** `measure_routing.py:102` and
`:164-172` consult only `classifier_gate_failures(report)`. A bank scoring 7.7%
accuracy exits 0.

    internal_bank: n=13 correct=1 accuracy=0.0769 safe_rate=0.0769 refused=1 clarified=0 misrouted=12
    EXIT CODE: 0

CI runs `measure_routing.py` without `--internal-bank`, so the instrument that
exists to detect the synthetic corpus failing to generalize is never executed
and could not fail a build.

**C9 — `not_collected` covers everything.** The `except InternalBankError` at
`measure_routing.py:91` renders "no cases collected" and "this bank contains a
customer email" identically. A pilot lead reading `not_collected` concludes they
need more cases, not that their file leaked an email.

**C10 — Retention is unenforced and un-cross-checked.** A bank declaring
`retention_days: 30` with a case declaring `365` loads. Nothing expires a bank.

    FINDING2 REPRODUCED: case retention 365d accepted inside a 7d bank;
    redacted_on='2026-13-45' accepted

**C11 — Two sibling rates cannot reconcile.** `override_count` and
`clarify_count` count runs; `correction_runs` is a set of `str` run IDs. They
share one denominator.

    ENG-16 REPRODUCED: 3 runs share run_id -> clarify_count=3 correction_runs=1
    clarify_rate=1.0 correction_rate=0.3333333333333333
    ENG-16b REPRODUCED: run_id=None -> override_count=1 correction_runs=0

**C12 — `review_checks_completed_rate` divides by all runs**, conflating
"never entered AE review" with "entered review and skipped checks". The
denominator should be `ready_for_ae_review`. Untested — `test_pilot_analysis.py:71`
asserts the count and never the rate.

**C13 — `pilot_analysis.py` has no entry point.** The plan names it as the
rehearsal instrument (`pilot-analysis-plan.md:84-88`). Its only export is
`summarize_rehearsal`; there is no CLI, no script, no caller. An operator
following the plan cannot run it. Its docstring also describes the wrong input
contract: `list_feedback` (`pilot_store.py:623`) returns a flat list, and the
signature requires a mapping.

**C14 — A whitespace-only `text` crashes the CLI.** `min_length=1` runs before
`strip_text`, so `"    "` passes the bank schema and then fails
`ObjectionInput`. `ValidationError` escapes the `except InternalBankError` in
`measure_routing.py:91`.

    ENG-9 REPRODUCED: ValidationError escapes measure_routing's except clause

### What the change set got right

Worth stating, because it is unusual and it is why the defects above were findable.

- The empty bank fails closed, and `not_collected` is recorded in both
  `manifest.py:203-217` and the committed manifest. A template that looks like
  a zero cannot be mistaken for a score.
- `evaluate_internal_bank(allow_tuning=True)` raises rather than measuring.
  The reasoning in the docstring is correct even where the guard is unreachable.
- `content_sha256` was regenerated correctly; `build_manifest() == load_manifest()`
  and `verify_manifest()` both pass.
- `test_regulatory_golden.py` now reads disputed facts from
  `legal/ai-act-excerpts.json` instead of hardcoding them, and the docstring
  states plainly that "a green suite is agreement with the record, not legal
  verification." That is the right shape for a repo whose legal record is
  counsel-pending.
- Card content never enters a summary. `test_internal_bank.py:166,171` and
  `test_pilot_analysis.py:82-83` assert that no case text reaches a report, and
  they pass.

### Documentation now overclaims

`CHANGELOG.md` states that "any `approved` status without a recorded decision
naming the card fails (`orchestrator/objection_copilot/counsel.py`)." C1-C5
make that false. `docs/READINESS.md:61` lists a bundle-building script under
Gate 1 while the gate state is unchanged — the gate closes when a human signs,
not when a script runs. Both need correcting in the same change as the fixes.

### Dual voices

CEO subagent: 25 findings. Eng subagent: 25 findings.
Codex (`codex exec`): unavailable — binary absent.

| Dimension | Codex | Eng subagent | Consensus |
|---|---|---|---|
| Counsel gate unsound | — | 4 critical (C1-C4) | N/A (1 voice) |
| Gate not wired to production | 17 | 10 | N/A (1 voice) |
| Redaction bypassable | 12 | 1 | N/A (1 voice) |
| Internal bank cannot gate CI | 10 | 6 | N/A (1 voice) |
| Headline estimand unmeasurable | 1 | — | N/A (1 voice) |
| Sequencing ahead of preconditions | 2 | — | N/A (1 voice) |
| Retention too short | 15 | — | N/A (1 voice) |
| Pilot denominators too weak | 6, 23, 25 | 15, 16 | N/A (1 voice) |

No consensus column is marked confirmed. Single-voice means single-voice. The
overlap between the two independent reviews on the counsel gate and the
redaction surface is the strongest signal in this report.

### Cross-phase theme

**Documentation states guarantees the code does not provide.** C6 vs the module
docstring, C1-C5 vs the CHANGELOG, C8 vs `README.md:75-79`'s own past
correction, C13 vs `pilot-analysis-plan.md:84`. The repo's honesty discipline
is applied to claims about the *law* and has not yet been applied to claims
about the *tooling*. Every one of these was found by taking a docstring
literally and running it.

### Error and rescue registry

| Failure | Current behaviour | Should be |
|---|---|---|
| Card 1.1 approved, decision names 11.1 | passes | raise |
| Card 1.1 approved, decision is `rejected` | passes | raise |
| Decision in a `### Withdrawn` subsection | counts as decided | not decided |
| Source pin approved, card not named | passes on card substring | raise on `reference_id` |
| Any `counsel_status="approved"` in code | no gate fires | `assert_counsel_status_gate()` at import/CI |
| Bank contains an email in `notes` | loads, report certifies no PII | refuse at load |
| Bank rejected for privacy | renders `not_collected` | distinct status, non-zero exit |
| Bank scores 0% | exit 0 | non-zero exit |
| Bank has 1 case | `accuracy: 1.0` | `insufficient` |
| Case retention exceeds bank retention | loads | refuse |
| `text` is whitespace only | traceback | `InternalBankError` |
| Duplicate `run_id` across runs | rates disagree | one denominator |
| `run_id` is a UUID | correction dropped | count runs, not IDs |

### Failure modes registry

| Mode | Likelihood | Impact | Detectability |
|---|---|---|---|
| Unapproved card shipped externally via C1-C4 | Low (needs 11.x card, today 15 cards max at 10.1) | Total — legal exposure | None. No test covers any of the four. |
| Same, via `rejected` row (C1) | **High** — the first counsel decision will be a rejection for some card | Total | None |
| Same, via source pin (C4) | Medium — pins are approved as a set | High | None |
| Customer PII committed in a bank `notes` field (C6) | Medium — the field is 500 free-text chars | High — regulatory, unrecoverable once committed | None; scan covers one field |
| PII echoed into CI logs (C7) | Medium | High | None |
| Held-out bank shows the product fails on real wording, and nobody sees it (C8) | **Certain** | High — the instrument is decorative | None. Exit 0. CI does not pass the flag. |
| Pilot reports a verified-next-step rate that was never captured (E1) | **Certain if the plan runs** | Total — the report is fabricated | The plan's own claim boundary forbids quoting it, but a bare rate travels |
| Day-1 events purged before verification (E2) | **Certain if the pilot runs at default retention** | High — silent data loss at day 30 | None |
| Internal bank used to tune, despite the guard (C10) | Medium | High — the measurement becomes a fit statistic | The guard is a boolean the bank author types |

### What already exists (do not rebuild)

- `orchestrator/security/pilot_metrics.py:42-43` already counts
  `clarify_weak` / `clarify_ambiguous` / `no_card_matched`. That is the
  coverage instrument the plan should use as its primary estimand.
- `build_counsel_package.parse_counsel_log` (`build_counsel_package.py:48-82`)
  is a correct row parser. `counsel.py` reimplements section extraction worse.
  One parser should serve both.
- `manifest.py` already hashes and verifies corpus inputs, including
  `template_sha256`. The same discipline pins the bank and makes `tuning_prohibited`
  structural rather than self-certified.
- `benchmarks/objection-copilot/human_calibration_template.json` and
  `orchestrator/evals/calibration.py` already implement double-scoring with
  adjudication. The internal bank should reuse it rather than invent a weaker
  single-rater field.
- `legal/ai-act-excerpts.json` is the single dated legal record.
  `test_regulatory_golden.py` already reads from it.

### Not in scope (deferred)

| Item | Why deferred |
|---|---|
| Wiring `assert_counsel_status_gate` into `service.py` / CI | Real and urgent, but it changes the serving path. Ship the corrected gate first, then wire it, so the wire-up cannot enshrine a broken check. |
| A by-AE pseudonymisation layer in the analysis path | `pilot_store` is tenant-scoped by email; nothing enforces the boundary. Needed before any real pilot, not before the tool is correct. |
| Bundle TTL / shred path for counsel working papers | Real. Separate change — it touches `legal/README.md` procedure, not this code. |
| `internal-objection-bank.TEMPLATE.json` not packaged in the wheel | Pre-existing pattern (`PLAYBOOK_PATH` already fails the same way). Not this change's debt. |
| The `11.x` substring collision specifically | Latent today: `STABLE_OBJECTION_IDS` tops out at `10.1`. C2's *test* belongs with the C1-C4 fix anyway. |

### Decision audit trail

| # | Phase | Decision | Class | Principle | Rationale | Rejected |
|---|---|---|---|---|---|---|
| 1 | Eng | Fix C1-C5 (counsel gate) before merging | Mechanical | P1 | Four reproduced false approvals in the legal control | Ship-as-is |
| 2 | Eng | Extend redaction scan to all free-text fields | Mechanical | P1 | C6 reproduced; current report certifies the opposite of the truth | Scan `text` only |
| 3 | Eng | Wire internal bank into `gate_failures` + exit code | Mechanical | P1 | C8 reproduced; an instrument that cannot fail is decoration | Report-only |
| 4 | Eng | Distinguish `not_collected` from `rejected` | Mechanical | P5 | One exception subclass; explicit beats clever | Leave conflated |
| 5 | Eng | Fix correction-rate denominator | Mechanical | P5 | Reproduced divergence; count runs, not ID strings | Dual denominators |
| 6 | Eng | Add negative tests for every reproduced defect | Mechanical | P1 | The suite passed 100% while all 14 defects were live | Rely on existing tests |
| 7 | Eng | Delete `INTERNAL_SOURCES` / `SAFE_BEHAVIORS` (unused) | Mechanical | P4 | No references; Literals duplicate them | Keep as documentation |
| 8 | CEO | Ship `verified_next_step` capture before the pilot window | Mechanical | P1 | Zero capture code exists for the headline estimand | Run the pilot |
| 9 | CEO | Raise `PILOT_RETENTION_DAYS` to cover 28+7 days | Mechanical | P2 | In blast radius; silent day-30 data loss | Leave at 30 |
| 10 | CEO | Make eligibility coverage-based, not taxonomy-based | **Taste** | P1 | Demotes the named estimand; changes what the plan reports | Keep taxonomy gate |
| 11 | CEO | Run the harm audit instead of the efficacy pilot | **Taste** | P2 | Diverts the stated goal; closes faster and needs no counsel | Run as written |
| 12 | CEO | Source the bank from pre-taxonomy objections only | **Taste** | P1 | `internal_ae_memory` post-dates the calibration drill | Keep all three sources |

Full test plan: `~/.gstack/projects/agentic-gtm/ratin-main-test-plan-20261012-020930.md`
(41 codepaths enumerated, 29 gaps, 4 state-coupled, 5 with no code at all.)
