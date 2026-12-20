# Readiness

> As-of: 2026-09-28. Two things are tracked here: an internal **10/10 rubric** for
> whether the code is a credible artefact, and the **external evidence gates** that
> this repository cannot close by itself.
>
> The rubric measures engineering quality. It does not authorise a pilot, and a 10/10
> score does not flip a single counsel gate.

## Summary

| | |
|---|---|
| Internal rubric | **9 / 10** — 9 of 10 criteria met, 1 partial |
| External gates closed | **0 of 6** |
| Blocking verdict | **Not authorised for an external pilot, production use, or live personal-data processing** |
| `OBJECTION_COPILOT_ENABLED` | `false` in `.env.example`. This repository has no deploy manifest |

---

## 1. The 10/10 rubric

Scored against the code in this repository, not against intent. Every "how it would be
proved" entry is a check a reviewer can run today.

| # | Criterion | Status | Evidence |
|---|-----------|--------|----------|
| 1 | **Cards are usable artefacts** — spoken 25–40 words, ≤2 claims; written 90–220 words; one discovery question; one next step | Met | `tests/test_objection_content.py` measures all 15 cards. Word counts: spoken 31–39, written 161–220, every card exactly 2 claims. |
| 2 | **Every claim carries a well-formed pinpoint to an official source** — *not* that the pinpoint supports the claim | Met | Every card carries two `SourceLocator`s with article/annex/paragraph locators, ELI permalinks on `eur-lex.europa.eu`, and a per-source `verification` state. Enforced by `has_pinpoint_locator`, `official_source_urls`, `amendment_reference_present`, `verification_state_recorded`. This is a **format** check. Whether a pinpoint supports the claim it sits on is Gate 1, and review has already found three pinpoints that were well-formed and wrong. |
| 3 | **No synthesised citations** | Met | `reference_id` is derived from instrument + provision. `source_ids_are_not_synthesised` fails any `EURLEX-`-prefixed id. The previous `EURLEX-<objection_id>` scheme is gone. |
| 4 | **The amending act is explicit, and pinpoints that nobody has checked say so** | Met | Every card cites Regulation (EU) 2026/1744. 9 amendment pinpoints are `unverified` and 3 are `contested` (review found them inconsistent with the amending act; they have been corrected and each names the `CD-###` row that settles it). Both states surface in the UI and in `advisory_reasons`. Counts are asserted by `test_pin_state_counts_are_reported_not_guessed` so this table cannot drift from the cards. |
| 5 | **Selection is deterministic, context-aware, and LLM-free** | Met | Weighted evidence from text, persona, offering/next step, and role. Sort key `(-total, objection_id)`. `test_selection_is_deterministic_across_repeated_calls` and `test_each_category_is_reachable_from_realistic_phrasing`. No provider key is needed or read on this path. |
| 6 | **Ties and weak matches clarify; they never guess** | Met | `MIN_STRONG_SCORE=4`, `AMBIGUITY_MARGIN=2`. `weak_match` and `ambiguous_match` both return `needs_human_review` with an empty `objection_id`, `sources == []`, and a candidate list. Zero evidence raises → HTTP 422. Asserted in `test_objection_copilot.py`. |
| 7 | **The score is not dressed up as a probability** | Met | `confidence` is gone. `match_score` + `score_is_calibrated: False` + a `score_basis` spelling out the raw evidence. The UI prints "Uncalibrated ranking signal, not a probability" and never a `%`. |
| 8 | **Quality is computed, not hardcoded** | **Partial** | 15 checks run against the real card content and drive `blocking_reasons`, `publishable_for_review`, and `measured`. **Not met:** the checks validate the card text and its citations, not whether the legal position is *correct*. No automated check can establish that; it needs counsel (Gate 1). |
| 9 | **The UI is keyboard-complete and injection-safe** | Met | No inline script, no inline handlers, `textContent`-only rendering, no HTML sink touched at runtime. All 9 advertised shortcuts driven with real key events against the real `app.js` in `tests/test_keyboard_ui.py`. |
| 10 | **A non-editable install works** | Met | Built a wheel, installed it into a clean target, and confirmed `import orchestrator` and `create_app()` succeed with `web/index.html`, `web/app.js`, `web/styles.css` and `orchestrator/evals/*.json` present. Declarations asserted in `tests/test_keyboard_ui.py`. |

**Score: 9 / 10.** Criterion 8 is partial by construction, and the reason is the point:
the tool can prove its own drafts are well-formed and well-cited, and it can prove it did
not invent a citation. It cannot prove the regulatory reading is right. That is Gate 1.

### Known engineering debt

| Item | Impact | Owner |
|------|--------|-------|
| `mypy` is gated on `orchestrator` only; `benchmarks/` and `tests/` are untyped | Lower-confidence types outside the product path | — |
| No metrics exporter or trace propagation | Pilot outcomes are counted as structured stdout events on a pinned logger, which is what a five-user pilot needs. A `/metrics` endpoint is not justified until the pilot grows. | — |
| Judge release-gate thresholds are unbaselined policy values (see §2 gate 5) | No judged run has validated them | evals owner |
| The hash-pinned lock covers only the platforms `pip-compile` resolved | A Windows-only resolution is not hash-pinned; the loose ranges remain as the fallback | release owner |

---

## 2. External evidence gates

None of these can be closed by writing code, and none of them is closed today. The
repository is deliberately shipped with the copilot switched off.

| # | Gate | What "closed" requires | Who closes it | Current state |
|---|------|------------------------|---------------|---------------|
| **1** | **Counsel approval of the cards and claims** | Every card's legal position reviewed and signed; `counsel_status` moved from `pending` to `approved` per card, each with a `CD-###` row in [`legal/COUNSEL-DECISION-LOG.md`](../legal/COUNSEL-DECISION-LOG.md) | Qualified counsel | **Open.** All 15 cards are `pending`. Nine amendment pinpoints are `unverified` and three are `contested` (found wrong by review, corrected, correction unconfirmed). A per-card review bundle can be generated with `python benchmarks/objection-copilot/build_counsel_package.py --output <dir-outside-the-repo>`; it assembles what counsel needs to read and approves nothing. Only a lawyer signing a row closes this gate. |
| **2** | **Controller identity and lawful basis** | Named controller, documented lawful basis per processing purpose, DPO sign-off | Controller + counsel | **Open.** A draft exists at [`legal/DPIA-ASSESSMENT.md`](../legal/DPIA-ASSESSMENT.md); it is a draft. |
| **3** | **Privacy notice and terms published** | [`templates/legal/PRIVACY-NOTICE-DRAFT.md`](../templates/legal/PRIVACY-NOTICE-DRAFT.md) and [`templates/legal/PILOT-TERMS-DRAFT.md`](../templates/legal/PILOT-TERMS-DRAFT.md) reviewed, finalised, and actually published to users | Counsel | **Open.** Both are templates. Not in use. This repository operates no service. |
| **4** | **Article 30 record of processing** | The record of processing activities is complete and matches what the app actually stores | Controller + DPO | **Open.** Draft at [`legal/ART-30-RECORD.md`](../legal/ART-30-RECORD.md). |
| **5** | **Judge quality and human agreement** | A judged run over the deduplicated held-out corpus with real, versioned judge provenance; the 60-case human calibration cohort scored by 2 raters with κ ≥ 0.80; release-gate thresholds re-baselined from those runs | Evals owner | **Open.** Classifier routing *is* measured (see below), but no LLM judge has ever run: `judge_runs: 0`, 0 human labels, all 8 judge gates fail closed on an empty metrics blob. |

### What is measured, and what that measurement is not

| Measured | Value | How to re-derive |
|----------|-------|------------------|
| Classifier routing accuracy, deduplicated dev+calibration | **1.0** (164/164) | `python benchmarks/objection-copilot/measure_routing.py` |
| In-taxonomy abstention rate | **0.0** (0/164), ceiling 0.02 | same |
| Classes with zero recall | none | same |

The measurement is de-contaminated: `orchestrator/evals/classifier_eval.leaked_keywords`
fails the build if any card keyword of 20+ characters appears verbatim in a
generated prompt. Before that repair, cards 7.3, 8.1 and 9.1 matched on phrases
copied straight out of the taxonomy text, and the 0.9878 measured then was a fit
statistic rather than an estimate of generalisation.

It is still **not** an accuracy claim about real customers. Every prompt is the
playbook's own objection inside one of four synthetic frames, so the corpus
cannot measure robustness to real phrasing, and the ground truth is itself an
unapproved draft (gate 1). The number says the router is stable and reproducible
on its own corpus. It says nothing about the law, and nothing about whether an AE
would send the answer.

A separate held-out instrument exists for internal redacted objections
(`orchestrator/evals/internal_bank.py`, template at
`benchmarks/objection-copilot/internal-objection-bank.TEMPLATE.json`). No
internal cases are committed, so its status is `not_collected`, and evaluating
an empty bank fails closed. When validated internal cases arrive they are
reported separately from the synthetic corpus and must never be used for tuning.
`benchmarks/objection-copilot/measure_routing.py --internal-bank <file>` is the
only way to run it, and its result is a gate: below `INTERNAL_BANK_MIN_CASES`
cases, or below `INTERNAL_BANK_MIN_RATE` accuracy or safe rate, the harness
exits non-zero. Until a real bank exists this gate is unexercised — CI does not
pass the flag, so nothing has yet proven the router handles wording the
taxonomy did not generate.

The pilot analysis plan itself is **blocked**
([`enablement/certification/pilot-analysis-plan.md`](../enablement/certification/pilot-analysis-plan.md)),
on Gates 1–3 above and on a fourth precondition of its own: nothing in the
system records a verified next step, so its headline estimand has no capture
path. `PILOT_RETENTION_DAYS` is 90 in `.env.example` for this reason.

| **6** | **Human-subject evidence** | Observed pilot outcomes from named users: objection → next-step rate, correction rate, time-to-draft | Pilot | **Open.** No pilot has run, and the plan is blocked: Gates 1–3 are open and there is no capture path for a verified next step. No deal-cycle or outcome claim may be made until it has. |

### What is deliberately *not* a gate

- **Benchmarks.** Designed, not run. Nothing in this repository measures model quality.
  Adding a benchmark result later must not be described as a result before it exists.
- **Certificate, seal, or conformity assessment.** The tool routes to cards. It does
  not certify anything, and it must not be described as a compliance product.
- **Any external claim of classification accuracy on real objections.** The routing
  number above is measured on a synthetic corpus derived from the same playbook the
  cards were written from. It is a regression floor, not a customer-facing claim.

---

## 3. Compliance posture of the tool itself

| Question | Answer | Where it is enforced |
|----------|--------|---------------------|
| Is this legal advice? | No. | `LEGAL_NOTICE` on every result; `legal-notice` element in the UI; disclaimer on the login panel. |
| Does it classify systems as high-risk? | No. It routes to a playbook card. | No classification output exists in the schema. |
| Does it send anything to a customer? | No. | The only writes are to the pilot store and the feedback table. |
| Does it call a model? | No. | No provider import on the request path. |
| Is counsel approval claimed anywhere? | No. | `counsel_status` is `pending` on every card and every source; `advisory_reasons` always contains `counsel_approval_pending`. |
| Can it be switched off? | Yes. | `OBJECTION_COPILOT_ENABLED`; `/healthz` returns 503 and writes are refused. |
| Is personal data handled? | Only if a pilot user pastes it, and they are told not to. | De-identification checkbox; the "do not paste" warning; retention purge at `PILOT_RETENTION_DAYS`, enforced on a timer as well as at startup. |
| Can a user get their data out or delete it? | Yes, themselves. | `GET /v1/account/export` and `DELETE /v1/account`, both self-scoped, both audited. Operator fallback is documented in `SECURITY.md`. |

---

## 4. How to re-score this

1. Run `pytest`, `mypy orchestrator`, `ruff check .`, `node --check web/app.js`, and
   `python .github/scripts/check_links.py`.
2. Re-run the criteria in §1 against the output. Criterion 8 stays partial until Gate 1
   closes — do not "fix" it by adding an automated legal check.
3. Update the rubric table and this date. Record any counsel outcome as a `CD-###` row
   and a `counsel_status` change in the same commit.
4. Re-date the claim register ([`playbooks/CLAIM-REGISTER.md`](../playbooks/CLAIM-REGISTER.md))
   if any source or review date moved.
