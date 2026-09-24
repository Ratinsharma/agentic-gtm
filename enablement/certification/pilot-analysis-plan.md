# Objection Copilot Four-Week Pilot Analysis Plan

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
