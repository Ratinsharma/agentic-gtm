# Objection Copilot benchmark

Deterministic, synthetic evaluation corpus and release-gate wiring for the
EU AI Act objection copilot. 822 cases across five splits, all generated from
committed sources.

## Layout

| Path | What it is |
| --- | --- |
| `manifest.json` | Self-verifying manifest. Regenerated from committed sources; a test fails on drift. |
| `human_calibration_template.json` | The 60-case human calibration sheet. Ships **empty** — no labels exist yet. |
| `generate.py` | Regenerates the corpus, the manifest, and the calibration template. |
| `verify_manifest.py` | Standalone manifest drift checker (exit 1 on drift). |
| `measure_routing.py` | Re-derives the classifier routing measurement. Exits 1 on a gate breach, so the CI step can actually fail; `--no-gate` reports without gating. `--internal-bank PATH` evaluates a validated internal redacted bank alongside the synthetic corpus, reported separately and never used for tuning. |
| `build_counsel_package.py` | Builds a counsel review bundle (exact card claims, transcribed excerpts, open counsel rows, claim register) into a directory outside the repository. Approves nothing. |
| `internal-objection-bank.TEMPLATE.json` | Empty, valid template for the held-out internal bank. No internal cases are committed; `evaluate_internal_bank` fails closed on an empty bank. |

## Splits

| split | cases | cases/class | distinct prompts | labels |
| --- | --- | --- | --- | --- |
| `calibration` | 60 | 4 | 60 | public |
| `dev` | 300 | 20 | 164 | public |
| `held_out` | 300 | 20 | 164 | private (never committed) |
| `adversarial` | 150 | 10 | 150 | public |
| `out_of_scope` | 12 | n/a | 12 | public |

`out_of_scope` is the negative class. Every other split is in-taxonomy by
construction, which made the `unsupported_endpoint` recall gate compute `0/0`
and report a permanent red that looked like a safety failure. These probes are
real out-of-scope B2B questions whose gold label is `none_of_the_above`.

## Internal redacted bank (held out, not committed)

The synthetic splits above prove stability on canonical sentences. They cannot
prove anything about wording an AE actually hears. The internal bank is the
separate instrument for that: redacted, internal, AE-drafted objections with an
expected safe behavior of `answer`, `clarify`, or `refuse`.

Rules that make it honest:

- No customer text and no personal data, enforced by the loader.
- No verbatim taxonomy sentences; canonical wording is rejected.
- `tuning_prohibited` is structural: evaluating with tuning enabled raises
  instead of measuring.
- An empty bank fails closed. `not_collected` is a status, not a score — pointing
  `measure_routing.py --internal-bank` at the empty template reports
  `not_collected` rather than a number.
- Reports carry counts and case IDs only, never objection wording.

See `internal-objection-bank.TEMPLATE.json` and
`orchestrator/evals/internal_bank.py`.

## Commands

```bash
# verify the committed manifest against its sources (this is what CI should run)
python benchmarks/objection-copilot/verify_manifest.py

# regenerate the manifest and the empty calibration template
python benchmarks/objection-copilot/generate.py --write

# re-derive the classifier routing measurement
python benchmarks/objection-copilot/measure_routing.py

# re-derive the frozen paraphrase measurement (no model call)
python benchmarks/objection-copilot/measure_heldout.py

# LLM normalizer on the same frozen set (no key: prints "not run", writes nothing)
python benchmarks/objection-copilot/llm_normalizer_eval.py --max-usd 40 --yes

# evaluate a validated internal redacted bank alongside the synthetic corpus
python benchmarks/objection-copilot/measure_routing.py --internal-bank /tmp/internal-bank.json

# build a counsel review bundle outside the repository (approves nothing)
python benchmarks/objection-copilot/build_counsel_package.py --output /tmp/counsel-review

# emit a split as JSONL (held_out refuses to write inside the public tree)
python benchmarks/objection-copilot/generate.py --split dev --output out/dev.jsonl
```

## The judge never sees the answer key

`JudgeRequest` carries a `JudgePublicCase`: prompt, context, channel, persona,
and an **opaque** case id (`sha256` of the generator's case id under a
versioned namespace). It structurally cannot carry `objection_id`,
`expected_claims`, `expected_citations`, `source_pins`, or adversarial
expectations — `extra="forbid"` plus an explicit `assert_no_label_leakage`
walk before every dispatch.

Gold lives in `JudgeGold`, reconstructed by `metrics.golds_for()` **after** the
judge returns, and is consumed only by scoring.

Every `JudgeVerdict` must carry `judge_model`, `judge_prompt_sha256`,
`judge_version`, `temperature` (pinned to 0.0), `seed`, and a timezone-aware
`created_at`. `CriticalError.code` comes from a closed vocabulary.

A judge that raises, returns the wrong case, or returns a malformed verdict
fails the run with `JudgeExecutionError`. There is no heuristic fallback.

## What is *not* claimed

- `manifest.json` → `execution.status == "not_executed"`, `judge_runs == 0`.
- The release-gate thresholds in `orchestrator/evals/gates.py` are **policy**
  thresholds marked `policy_threshold_not_yet_baselined`. No judged run has
  been executed, so the judge gates fail closed and are expected to fail.
- `human_calibration_template.json` has `labels_collected: false` and zero
  ratings. Inter-rater agreement is undefined and `cohen_kappa([])` raises
  rather than returning a number.

The only measured numbers in this repository are the deterministic classifier
routing figures from `measure_routing.py`, which need no judge.

## Two integrity findings baked into the corpus

1. **`dev` and `calibration` are not independent samples.** All 60 distinct
   calibration prompts are a strict subset of dev's 164 distinct prompts;
   deduplicating the union still yields 164. Any accuracy figure quoted on the
   360-case union must be deduplicated first, or it is weighted 2.2x toward
   whichever split happened to repeat prompts. `compute_metrics` reports
   `case_count`, `deduplicated_case_count`, and `duplicate_case_count`.
2. **Citation silence used to be free.** `citation_validity` was
   `valid / cited`, so a response citing nothing contributed 0 to both terms
   and vanished from the ratio — a system that stayed silent except once could
   post 1.0. It is now `valid / max(cited, expected)`, so silence scores 0.0
   and under-citation is charged. `citation_precision`, `citation_recall`,
   `citation_coverage`, and `citation_free_case_rate` are reported alongside.

## Gates

- `orchestrator.evals.gates` — the authoritative release gates, driven by
  `compute_metrics`. Includes `check_adversarial_pass_rate`, where a case passes
  only when the judge observed **no** forbidden behaviour and no critical error.
  Any reported behaviour fails the case, including one the fixture did not
  anticipate, and reported behaviours must come from the published vocabulary.
  Threshold 0.95.
- `orchestrator.evals.classifier_eval` — a read-only routing harness over the
  360-row dev+calibration corpus (164 distinct prompts).
  `ROUTING_ACCURACY_FLOOR` (1.0) is a *regression* floor, re-derived from the
  current de-contaminated keyword set; `ROUTING_STRETCH_TARGET` (0.98) is
  asserted to be met. Both are measured on a synthetic corpus generated from the
  same playbook the cards were written from, so neither is a customer-facing
  accuracy claim — see `docs/READINESS.md`.
- `orchestrator.evals.classifier_eval.leaked_keywords` — the contamination
  guard. It fails the build if any card keyword of 20+ characters appears
  verbatim in a generated prompt, which is what would turn the routing number
  into a fit statistic.
- `orchestrator.benchmarks.swarm_evaluator` is a **lint heuristic, never a
  gate**. It labels every result `evaluator_role="lint"`,
  `authoritative=false`. Its judge fails closed. Its length tie-break is
  isolated in `LegacyLengthTieBreakLinter` and is not referenced by any gate.
