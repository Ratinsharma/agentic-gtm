# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Held-out metric `clarify_gold_category_rate` (clarify outcomes whose category equals `gold_category`, over in-scope items). Cards, keywords, and thresholds unchanged.
- Key-gated LLM normalizer eval (`benchmarks/objection-copilot/llm_normalizer_eval.py`): Haiku 5.5 structured output goes only to `class_override`. No key prints `not run` and writes nothing.
- `scripts/run_paid_evals.ps1` and `scripts/run_paid_evals.sh` run the firewall eval (arms A, B, C, k=3) and the normalizer eval under one `--max-usd` cap (default 40).
- `agentic-gtm eval` lists free and key-gated evals and the latest result.

## [0.2.0] - 2026-12-20

Evidence or silence. No git tag and no GitHub release are created here.

### Added

- Guardrailed BDR loop: local research, a writer, the Claim Firewall, and a human approval queue. Offline is the default. The anthropic backend stays key-gated and was not called for this entry.
- `harbourline-logistics` demo account. `--writer scripted-naive` on that account plants a blocked first draft, and the rewrite drops the blocked sentences.
- Static trace viewer in `site/` (vanilla JS, no build). Card text comes from `agentic-gtm export-cards --json`. Every exported card is labelled pending counsel.
- OpenTelemetry GenAI spans behind the `[otel]` extra. Conventions are still Development. Span attributes carry hashes, not prospect or objection text. See `docs/OTEL.md`.
- Firewall eval harness under `evals/firewall/`. No results file is committed. The held-out objection-router file is `benchmarks/objection-copilot/heldout_paraphrases.v1.results.json` (synthetic, unreviewed).
- Demo walkthrough `assets/demo.mp4` and `assets/demo.gif`, plus `assets/social-preview.png`.
- `docs/WHY.md` is a draft for the repo owner to rewrite.

### Changed

- README describes the guardrailed agent. The measured table is rendered by `orchestrator/measured.py` from committed result files.
- Package version in `pyproject.toml` and `CITATION.cff` is 0.2.0.

## [0.1.0] - 2026-09-27

> Changelog entry for the work dated 2026-09-27. No git tag was created for it.
> The test count below is measured, not estimated; CI is the source of truth.

### Added

- **The counsel gate is on the serving path.** When `OBJECTION_COPILOT_ENABLED` is true,
  `web_app` evaluates `assert_counsel_status_gate` once per process: any card or source
  pin marked `approved` without a backing `Decided` row in the counsel decision log —
  or a log the process cannot read — refuses drafts with reason `counsel_gate_failed`,
  fails `/readyz` with its own `counsel_status_backed` check, and 503s the legacy health
  endpoint. The feature flag is left alone, so an operator can tell "flag off" from
  "gate failed" in every response. Previously this existed only in the test suite, so an
  unbacked approval could have been served. The decision log now ships as package data
  so a non-editable install can verify approvals at all.
- **Objection Copilot — rewritten approved cards.** All 15 cards now carry a genuinely
  usable payload instead of the taxonomy's claim list: a **spoken script of 25–40 words
  making at most two claims**, a **written follow-up of 90–220 words**, one discovery
  question, and one concrete next step. Word counts are enforced at runtime
  (`SPOKEN_MIN_WORDS`/`SPOKEN_MAX_WORDS`, `WRITTEN_MIN_WORDS`/`WRITTEN_MAX_WORDS`,
  `MAX_CLAIMS`) and measured in tests. No card promises a compliance outcome, carries an
  inline URL, or omits the counsel boundary.
- **Real pinpoint source locators.** Every card now cites two instruments with
  article/annex/paragraph locators, a stable ELI permalink, an as-of date, and a
  per-source `verified` / `unverified` state. Regulation (EU) 2024/1689 at
  `https://eur-lex.europa.eu/eli/reg/2024/1689/oj` and Regulation (EU) 2026/1744
  ("Digital Omnibus on AI", OJ L, 2026/1744, 24.7.2026) at
  `https://eur-lex.europa.eu/eli/reg/2026/1744/oj`. The amending act is now named
  explicitly on every card; the nine amendment pinpoints that could not be confirmed
  against the consolidated post-amendment text are marked `unverified` and carry the
  note "counsel must confirm it before the card is used externally". They are surfaced
  in the API response, in the UI, and in `quality.advisory_reasons`.
- **Context-aware deterministic selection.** The route now uses the context the UI
  already collects — `role`, `persona`, `offering`, `desired_next_step` — as four weighted
  evidence channels (text 3, persona 2, context 2, role 1) alongside objection-text
  keywords, with word-boundary keyword matching. Cards are ranked by `(-total,
  objection_id)` so equal scores never resolve to insertion order. Still no LLM anywhere
  on this path.
- **Deterministic class override.** `ObjectionInput.class_override` pins a card by its
  exact stable id. An unknown id is rejected with the list of known ids rather than
  matched approximately. Reported as `match_method: "override"`.
- **Clarify instead of guess.** Ties and weak matches now return a
  `needs_human_review` result with a `Clarification` block (`weak_match` or
  `ambiguous_match`), a question, and a ranked candidate list. Such a result carries
  **no card text and no sources**, `classification.objection_id` is empty, and
  `quality.publishable_for_review` is `false`. Thresholds are exported as
  `MIN_STRONG_SCORE = 4` and `AMBIGUITY_MARGIN = 2`. Zero evidence still raises, which the
  HTTP layer turns into 422.
- **Channel-selected output.** `ObjectionInput.channel` now drives the result, not just a
  label: `spoken` makes the spoken script primary, `written` makes the written follow-up
  primary, `both` makes the written follow-up primary and keeps the spoken script as the
  secondary. `CopilotResponse.primary` is a `ChannelOutput` with an explicit label.
- **Measured `QualityResult`.** `publishable_for_review`, `blocking_reasons`, and
  `measured` are now derived from 15 checks that run against the real card content —
  spoken and written length, claim budget and shape, question and next-step form, inline
  citations, control characters, keyword coverage, pinpoint presence, official source
  hosts, amendment reference, non-synthesised reference ids, verification state, and
  channel/primary agreement. `advisory_reasons` surfaces `counsel_approval_pending`,
  `unverified_amendment_pinpoint`, and `score_is_uncalibrated`. `QualityResult` is no
  longer a hardcoded `publishable_for_review=True`.
- **Keyboard-complete pilot UI.** Implemented the advertised **Ctrl+Enter** submit, a
  **Category override** select populated from `GET /v1/catalog`, real **response channel
  behaviour**, **source pinpoint display** (instrument, locator, reference id, as-of
  date, counsel status, verification state and note), and a real **no-results state** that
  hides the result, shows the server's message, renders every approved category as a
  focusable `<button>`, and re-runs with the override when one is chosen. Added five
  advertised shortcuts (`o`, `n`, `c`, `k`, `r`) that are inert while typing in a field.
  Rendering remains `textContent`-only: no `innerHTML`, `outerHTML`,
  `insertAdjacentHTML`, `document.write`, or markup in template literals, and no inline
  script or inline event handler in the page.
- **`tests/test_objection_content.py`** — 274 content-contract tests over the 15 cards:
  length budgets, claim shape, prose form, question/next-step form, no invented
  citations, no compliance guarantees, counsel boundary language, source pinpoints, ELI
  URLs, verification labelling, and keyword hygiene.
- **`tests/test_keyboard_ui.py`** — 47 tests over the UI in three layers: static
  structure of `web/index.html` (no inline script or handlers, local assets only, shortcut
  list integrity), static rendering rules for `web/app.js`, and behaviour driven through
  Node against a DOM shim that records any attempt to touch an HTML sink. Asserts all nine
  advertised shortcuts, that they yield to typing, the channel behaviour, the override
  request shape, the clarify and no-results states, the source pinpoint rendering, the
  CSRF and idempotency headers, and the packaging declarations.
- **Packaging: a non-editable install now works.** `web/` is declared a package
  (`web/__init__.py`) and `index.html`, `app.js`, `styles.css` are declared
  `[tool.setuptools.package-data]`, because `orchestrator/web_app.py` resolves its asset
  root as `<site-packages>/web`. `orchestrator/evals/*.json` is now shipped as package
  data too — `taxonomy.py` and `adversarial.py` read those files at **import time**, so a
  wheel without them could not `import orchestrator` at all. `integrations` was missing
  from the wheel and is now included. Verified by building a wheel and importing it from
  a clean target directory. Console entry point `agentic-gtm-copilot` is unchanged and
  still what `render.yaml` starts.
- **Dependency sync.** `requirements.txt` now matches `[project.dependencies]` in
  `pyproject.toml` exactly (it was missing `pydantic`). `asyncpg` and `defusedxml` are
  present in both and are asserted to stay in sync by a test.
- **`docs/ARCHITECTURE.md`** — request flow, the selection contract, why the match score
  is not a probability, the full quality-check table, card and source model, the pilot
  surface, front-end rules, and packaging.
- **`docs/TROUBLESHOOTING.md`** — the counsel gate, auth setup, runtime failures,
  product behaviour including the two distinct "no draft" states, the keyboard table, and
  the development checks.
- **`docs/READINESS.md`** — the 10/10 rubric (currently **9/10**, with criterion 8 partial
  by construction) and the six **external evidence gates**, all of which are open. Records
  the known engineering debt.

### Changed

- **The routing harness says what a pass means.** `measure_routing.py` labels the
  splits line as a regression gate over synthetic canonical frames and states in the
  closing gates line that passing proves stability on the corpus's own sentences, not
  real AE wording. The number was always this; the output no longer lets a reader
  quote `recall=1.0000` as a quality claim.
- **`architectures/` moved to `experiments/architectures/`.** The system-design
  diagrams are designs, not results; they no longer sit at the top level alongside the
  product. `research-swarm/` stays where it is — it is the swarm's runtime home and is
  referenced by code.
- **README cut roughly in half.** The copilot is the lead; swarm, CRM integrations and
  enablement are one paragraph of context tagged as designs, not results. AUTHOR.md is
  one paragraph and a contact block; the self-reported numbers table is gone.
- `Classification.confidence` is **gone**. It is replaced by `match_score` plus
  `score_is_calibrated: false`, a `score_basis` that spells out the raw weighted
  evidence, and an `unverified pinpoints` advisory. The UI renders
  "Match score 0.60 (keywords)" with the sentence "Uncalibrated ranking signal, not a
  probability" and never a percentage. A hit count is no longer presented as a
  probability anywhere in the product.
- `SourceReference` replaced the single `source` / `source_title` pair with a list of
  `SourceReference` records carrying `reference_id`, `instrument`, `locator`, `url`,
  `as_of`, `verification`, `verification_note`, and `counsel_status`.
- `ObjectionInput.objection_id` was renamed to `ObjectionInput.class_override` and is now
  honoured exactly, with unknown ids rejected.
- `ObjectionResult` gained `clarification` and a `channel`-aware `response`; it now
  carries `status: "needs_human_review"` for weak, ambiguous, and quality-blocked results
  rather than always claiming `ready_for_ae_review`.
- `copilot.catalog()` now returns source locators, persona and context keywords, and role
  affinity per card, so the UI can populate the category override without duplicating
  taxonomy knowledge.
- `pyproject.toml` description now names the product rather than only the research swarm;
  the console-script table is ordered copilot-first and annotated.
- README rewritten: a real CI badge (the actual `ci.yml` workflow, plus `links` and
  `security`), **no test counts** (they go stale; the badge and CI are the source of
  truth), the repo map now covers `enablement/`, `integrations/`, `sequences/`,
  `assets/`, `benchmarks/`, `legal/`, `orchestrator/evals/`, and `docs/`, plus the
  counsel-gate setup, the environment-variable table, the keyboard reference, the check
  commands, and an explicit "how the Copilot behaves" section.
- `.env.example` and `render.yaml` are consistent: the pilot variables, `LOG_LEVEL`,
  `HOST`, and `PILOT_RETENTION_DAYS` line up, and `OBJECTION_COPILOT_ENABLED` is `false`
  in both.

### Security

- **Synthesised citations removed.** The previous code generated
  `source_id = f"EURLEX-{objection_id}"` — an identifier that looked like a EUR-Lex
  reference while pointing at nothing. Reference ids are now derived from the instrument
  and provision (`EU-2024-1689-ART-6-ANNEX-III`), are asserted never to be `EURLEX-`
  prefixed, and each carries a real locator and a real permalink.
- **Quality gating is computed, not asserted.** A card whose text, citations, or
  verification state fails any check is no longer presented as publishable; it is blocked
  with the failing `check_id` listed.
- **Bounded, allow-listed sources.** A card citing a host outside
  `eur-lex.europa.eu` / `data.europa.eu` / `publications.europa.eu`, or a non-`https`
  URL, is blocked.
- **No HTML injection surface in the UI.** All API-derived values are written through
  `textContent` into text nodes. Objection text and card text are attacker-influenced, so
  no HTML sink is reachable; this is now enforced statically and at runtime.
- **No inline script or inline handlers**, consistent with the app's `script-src 'self'`
  Content-Security-Policy.

### Fixed

- **`requirements.lock` was stale and the CI packaging job was red on `main`:**
  `pip-compile` reuses an existing lock's pins unless `--upgrade` is passed, so new
  releases had silently drifted past seven pinned versions (`aiohttp`, `asyncpg`,
  `certifi`, `multidict`, `pydantic`, `pydantic-core`, `python-dotenv`). Recompiled
  with a fresh resolve; the lock-check job compares requirement lines only, so a re-run
  must now converge.- The advertised **Ctrl+Enter** shortcut did nothing; it is now implemented and tested.
- The category override control did not exist; the copilot had no way to accept an
  explicit category, so a wrong automatic match could not be corrected.
- The `channel` field was accepted and then ignored: both formats were always returned and
  the UI always showed both. Channel now selects the primary artefact and drives what the
  UI renders.
- A tie in keyword scoring previously resolved to whichever card came first in
  dictionary order. Ranking is now `(-total, objection_id)` and near-ties return a clarify
  result instead.
- A single keyword hit was enough to present a legal-adjacent draft as a confident match.
  `MIN_STRONG_SCORE` now requires more, and a weak match clarifies.
- Source pinpoints were not displayed anywhere; only a bare title and URL were shown.
- There was no no-results state: a 422 set an error string and left the previous result on
  screen, so an AE could mistake a stale draft for the answer to the current objection.
- `match_score` is now exposed with an explicit uncalibrated flag instead of a
  `confidence` field that read as a probability.
- The review checklist was not reset between runs, so a previously ticked box looked like
  a confirmation for a new draft.
- `requirements.txt` was missing `pydantic`, so a `requirements.txt`-only install could
  not import the copilot schemas.
- The wheel shipped no web assets and no `orchestrator/evals/*.json`, so a non-editable
  install served a 404 and could not import at all.
- `integrations` was not included in the wheel.

### Evaluation

- The objection eval corpus, its public/private split, the adversarial fixtures, the
  out-of-taxonomy probes, the calibration harness, and the routing gates live under
  `orchestrator/evals/` and `benchmarks/objection-copilot/`.
- **Superseded:** an earlier entry in this cycle recorded
  `test_in_taxonomy_abstention_meets_the_policy_ceiling` as an open failure at 7.32%
  abstention on classes 7.3, 8.1 and 10.1. Three cards matched on phrases copied
  verbatim out of the taxonomy text the corpus is generated from, so the router was
  being graded on strings it had been repaired against. The de-contamination guard
  (`classifier_eval.leaked_keywords`) now fails the build if any card keyword of 20+
  characters appears in a generated prompt; measured abstention is 0.0 and
  `test_in_taxonomy_abstention_meets_the_policy_ceiling` passes as a blocking test.
- What the routing number is and is not: deduplicated routing accuracy is 1.0 on 164
  distinct prompts, measured with the context the product collects. Every prompt is
  the playbook's own objection for its class inside one of four synthetic frames, so
  this is a regression floor on a deterministic lookup, not evidence that the router
  works on what buyers say. The `out_of_scope` split is measured separately and
  currently refuses or asks for clarification on 12 of 12 real out-of-scope questions.
- No LLM judge has ever run: `judge_runs: 0`, zero human calibration labels, and all
  eight judge release gates fail closed on an empty metrics blob. That is unchanged
  and is Gate 5 in `docs/READINESS.md`.

### CI

- The `tests` badge now points at the real `ci.yml` workflow instead of a static
  `tests-passing` image, so it reports the truth. `links` and `security` badges were
  added for the other two workflows.
- The UI test suite is included in the default `pytest` run. The behavioural layer needs
  `node`; CI now installs it, and a missing `node` in CI **fails** the build instead of
  skipping, because a green build in which the shortcut claims went unverified reads
  exactly like one in which they were verified. Locally the skip stays friendly.
- A new test asserts `requirements.txt` and `[project.dependencies]` declare exactly the
  same set, so `asyncpg` and `defusedxml` cannot drift apart again.
- Two further jobs: `postgres` runs the persistence contract against PostgreSQL 16, and
  `evals` verifies the corpus manifest, re-derives the routing measurement, and asserts
  the release gates. `measure_routing.py` now exits non-zero on a gate breach, so the
  step can actually fail.
- Packaging is now genuinely tested in CI: a `packaging` job builds the wheel and
  imports it from a clean target, asserting the web assets, the eval JSON and
  `legal/ai-act-excerpts.json` are all present. Building the wheel for real is how the
  missing `legal/` package data was found — a text assertion on `pyproject.toml` had
  been reported as proof of a working non-editable install, and it was not proof.

### Known open items

- All six external evidence gates in [`docs/READINESS.md`](./docs/READINESS.md) are open.
  All 15 cards are `pending` counsel review; nine amendment pinpoints are `unverified` and three are `contested`.
- The eight judge release-gate thresholds in `orchestrator/evals/gates.py` are unbaselined
  policy values, validated only by a stub judge.
- The hash-pinned lock covers only the platforms `pip-compile` resolved. A Windows-only
  resolution is not covered, so the loose ranges in `requirements.txt` remain the fallback.
- `mypy` is gated on `orchestrator` only; `benchmarks/` and `tests/` are untyped.

### Moved in this cycle

- **Pilot evidence is now counted, not remembered.** `orchestrator/security/pilot_metrics.py`
  emits one structured event per outcome from a closed vocabulary — `draft_ready`,
  `draft_blocked`, `clarify_weak`, `clarify_ambiguous`, `no_card_matched`, `replayed` — so
  Gate 6 can be answered from logs instead of reconstructed. It is a separate emitter with
  its own allowlist rather than an extension of the security audit trail, whose narrow field
  set is a property worth keeping. A refusal is its own outcome: the system declining to
  guess is correct behaviour, and folding it into a failure rate would make safety look like
  defect. The logger's level is pinned, because a counter that silently stops counting
  produces a gap that reads as "nobody was refused".
- **Supply chain is pinned, not documented.** `requirements.lock` is a hash-pinned
  resolution of `requirements.txt`; CI proves it resolves under `--require-hashes` and fails
  if it drifts, so the lock can never resolve to a version the ranges exclude. `pip-audit`
  runs against the ranges rather than the lock, which is the stronger of the two — it
  resolves them itself and so reports an advisory for anything installable today. Every
  GitHub Action is pinned to a commit SHA, with the major tag kept in a trailing comment so
  Dependabot still tracks it, and `.github/scripts/pin_actions.py` fails the Security
  workflow if a reference is re-pointed at a tag.
- **The wheel carries real project metadata** — keywords, classifiers marking it pre-alpha,
  and `project.urls`. `Development Status :: 2 - Pre-Alpha` is accurate: this has never
  been used by a customer, and the package page should not imply otherwise.
- **Realism work is separated from regression work.** A held-out internal redacted
  objection bank now has an intake format, redaction and no-tuning rules, and its own
  measurement (`orchestrator/evals/internal_bank.py`, template at
  `benchmarks/objection-copilot/internal-objection-bank.TEMPLATE.json`). No internal cases
  are committed, so its status is `not_collected`; an empty bank fails closed. A counsel
  review bundle can be built outside the repository
  (`benchmarks/objection-copilot/build_counsel_package.py`). `counsel.py` refuses an
  `approved` status that no `Decided` row approves, matching material by whole
  identifier — an `open`, `rejected`, or `superseded` row approves nothing, a decision
  about card `11.1` does not approve `1.1`, and a source pin needs a decision naming the
  pin rather than the card it hangs from. Internal rehearsal summaries count correction
  burden from stored runs and feedback without quoting content
  (`python -m orchestrator.pilot_analysis --ae <email>`). None of this closes Gate 1,
  Gate 5, or Gate 6, and the counsel gate is enforced by the test suite, not yet on the
  serving path.
- **The held-out bank can now fail a build.** `measure_routing.py --internal-bank`
  previously printed the result and exited 0 whatever it found; a bank scoring 7.7%
  accuracy was a passing run. Bank accuracy and safe rate are now gates
  (`INTERNAL_BANK_MIN_CASES`, `INTERNAL_BANK_MIN_RATE`), a bank too small to score
  reports as below the minimum rather than as a rate, and a bank rejected for a redaction
  or retention violation exits non-zero as `rejected` instead of being rendered
  `not_collected` alongside a genuinely uncollected one.
- **Redaction covers every free-text field, and says so.** The loader scanned the
  objection text only, so a customer email in `notes` loaded and the report then emitted
  `contains_personal_data: false` beside it. All free-text fields are scanned now,
  validation errors no longer echo the offending value into logs, `redacted_on` is a real
  date, and a case cannot declare a longer retention than the bank containing it.
- **The pilot plan records that it cannot run.** `pilot-analysis-plan.md` opens with its
  four unmet preconditions. Its headline estimand has no capture path anywhere in the
  system, so a report produced today would describe a study nothing instrumented.
  `PILOT_RETENTION_DAYS` moved to 90 in `.env.example` and `render.yaml` because the
  default 30 purges day-1 events before their seven-day verification closes.

### Earlier in this cycle

- **Packaging** — `pyproject.toml` with PEP 621 project metadata (`agentic-gtm`),
  console entry points, pytest/ruff/mypy configuration, and `requirements-dev.txt`
  for development tooling.
- **Test suite** — pytest across the modules under `tests/`: import smoke, config, API
  server unit, API auth policy, CRM stage maps, CRM API unit, deal stage automation,
  run-swarm unit, regulatory golden file, model router, missing-key behavior,
  schemas/tools, and swarm evaluator, plus shared fixtures in `conftest.py`.
- **CI workflows** — `.github/workflows/ci.yml` (pytest matrix across Python
  3.10/3.11/3.12, least-privilege `contents: read`, concurrency grouping) and
  `.github/workflows/links.yml` (link checker driven by
  `.github/scripts/check_links.py`), plus Dependabot config.
- **Security hardening** — API authentication policy for `api_server.py`,
  fail-closed behavior on missing API keys, `.env.example` for secret
  onboarding, `SECURITY.md` disclosure policy, and `.pre-commit-config.yaml`.
- **GDPR-compliant outbound playbook** — `playbooks/ireland-ae-outbound-sequence.md`
  rewritten for GDPR-compliant outbound (lawful basis, opt-out handling).
- **EU AI Act regulatory corrections** — `orchestrator/ireland_ai_act.py`
  corrected to Regulation 2026/1744: obligation applicability dates, article
  map, and penalty framework.
- **Real evaluator with quality gate** — `orchestrator/benchmarks/swarm_evaluator.py`
  replaces stub scoring with banded verdicts (REJECT through strong pass) and a
  quality gate on swarm runs.
- **Scout tools** — `orchestrator/tools/` package with web scouting tooling for
  GitHub and arXiv source collection.
- **CRM API integrations** — `integrations/` package with Salesforce and
  HubSpot API clients and `workflows/crm_sync.py` for stage synchronization.
- **Sequencer bridge** — `integrations/sequencer.py` and
  `sequences/ireland-ae-30day.yaml` connecting the playbook to outbound tooling.
- **Call block** — `playbooks/call-block.md` for discovery-call handling.
- **Enablement assets** — `enablement/` with role guides (AE, SDR, CSM), a
  30-60-90 ramp plan, certification quiz/sign-off, and a paste-anywhere index.
- **ROLLOUT.md** — phased deployment guide from pilot to production.
- **Playbooks infrastructure** — `playbooks/README.md` index,
  `playbooks/_TEMPLATE.md` authoring template, and
  `playbooks/outbound-import.md` import guide.
- **Benchmarks scripts** — `benchmarks/scripts/` runners
  (`run_framework_comparison.py`, `run_model_routing.py`,
  `run_swarm_size.py`) with shared harness `_common.py`, and result dirs for
  framework-comparison, model-routing, and swarm-size studies.
- **AUTHOR.md** — author background and contact page linked from the README.
- Legal/content Phase 0: corrected the Ireland outbound framing to Irish S.I. 336/2011
  Reg 13, added controller/DPO approval placeholders, replaced the invented non-MEDDPICC
  element with `Paper Process`, aligned the 15-objection/10-category taxonomy, removed
  unmeasured outcome claims, and added `playbooks/CLAIM-REGISTER.md`.
- Updated the README and rollout plan to position the repo as an EU AI Act Objection
  Copilot for AEs and a counsel-gated five-AE private-staging pilot.
- `requirements.txt` trimmed to runtime-only dependencies with bounded version
  pins; dev tooling moved to `requirements-dev.txt` and canonical metadata to
  `pyproject.toml`.
- CRM deal stage maps fixed so orchestrator stages map correctly to
  Salesforce/HubSpot pipeline stages.
- `README.md` rewritten product-first: what the product does and how to run it,
  with author detail moved to `AUTHOR.md`.
- Research outputs under `research-swarm/output/` relabeled as dated research
  samples rather than production findings.
- Dead code removed: `orchestrator/patterns.py` (superseded by the
  `orchestrator/workflows/` single- and multi-agent pattern modules),
  `orchestrator/monitoring/cost.py`,
  `orchestrator/monitoring/evaluation.py`, and
  `orchestrator/ireland_gtm_playbook.py`.
- `linkedin-api` dependency (unmaintained, scraping-based) removed from
  `requirements.txt`.
- Fabricated claims and unverified statistics removed from research outputs and docs.
- Broken imports left behind after module removals and package reorganization
  (`__init__.py` exports across `orchestrator/`, `workflows/`, and `tests/`).
- Broken internal and external links (enforced by the new link-check CI job).
- Placeholder text in playbooks, enablement assets, and module docstrings.
- Typos, including "seperate" → "separate" and a log-level string typo.

[Unreleased]: https://github.com/Ratinsharma/agentic-gtm/commits/main
