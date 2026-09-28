# Architecture

> As-of: 2026-09-27. This document describes what the code does today. Anything marked
> **designed, not measured** or **planned** is not a result.

## 1. Two products in one repository

| Path | What it is | Uses an LLM? |
|------|------------|---------------|
| `orchestrator/objection_copilot/`, `orchestrator/web_app.py`, `orchestrator/pilot_auth.py`, `orchestrator/pilot_store.py`, `web/` | The **Objection Copilot**: a deterministic, card-backed drafting tool for AEs. | **No.** No provider key is required and no model is called on the request path. |
| `orchestrator/models.py`, `orchestrator/run_swarm.py`, `orchestrator/production_orchestrator.py`, `orchestrator/tools/`, `research-swarm/`, `benchmarks/scripts/` | The **offline research swarm**: multi-agent research, evaluation, and benchmark tooling. | Yes. Requires a provider key and fails loudly when one is absent. |

The split is deliberate and load-bearing. The Copilot is the part an AE touches, so it
has to be reproducible, auditable, and cheap; the swarm is the part that produces the
research the playbooks are built from, so it is allowed to be slow and probabilistic.
Do not let a model call creep onto the Copilot path — see §5.

## 2. Copilot request flow

```
browser (web/index.html, web/app.js)
  │  same-origin, session cookie + X-CSRF-Token, Idempotency-Key
  ▼
orchestrator/web_app.py  (aiohttp)
  ├── security middleware        CSP, X-Frame-Options, no-store, Referrer-Policy
  ├── _enabled()                 OBJECTION_COPILOT_ENABLED gate (healthz + create)
  ├── _protected / _protected_write
  ├── ObjectionRequest.model_validate(payload)     extra="forbid", length limits
  ├── idempotency dict keyed (email, Idempotency-Key) -> (run_id, request sha256)
  │       same key + same body  -> 202 replay (Idempotent-Replay: true)
  │       same key + other body -> 409 IDEMPOTENCY_CONFLICT
  ├── ObjectionCopilot.respond(request)             ← pure, no I/O
  │       UnsupportedObjectionError -> 422 UNSUPPORTED_OBJECTION
  └── pilot_store.save_run(email, payload)         Postgres, or in-memory
  ▼
browser renders result with textContent only
```

### 2.1 Selection inside `ObjectionCopilot.respond`

All of it is in [`orchestrator/objection_copilot/service.py`](../orchestrator/objection_copilot/service.py)
and is a pure function of the request plus the card set.

1. **Override.** If `objection.class_override` is set, that exact stable id is used. An
   unknown id raises — there is no fuzzy id matching and no nearest-neighbour fallback.
   `match_method` becomes `override` and `match_score` becomes `1.0` as a statement of
   provenance, not a measurement.
2. **Score.** Otherwise every card is scored from four evidence channels:
   objection-text keywords (weight 3), persona keywords (2), offering / desired-next-step
   context keywords (2), and role affinity (1). Keyword matching is word-boundary aware
   so `date` does not match inside `update`.
3. **Rank.** Cards are sorted by `(-total, objection_id)`. The id tiebreak means equal
   scores never resolve to dictionary or insertion order, so the ranking is reproducible.
4. **Decide.**
   - `total == 0` → raise `UnsupportedObjectionError`. The HTTP layer returns
     422 `UNSUPPORTED_OBJECTION`. Refusing is a valid outcome; guessing is not.
   - `total < MIN_STRONG_SCORE` (4) → `needs_human_review`, `match_method: "clarify"`,
     reason `weak_match`. One keyword hit is not enough to hand someone a legal-adjacent
     draft.
   - runner-up within `AMBIGUITY_MARGIN` (2) of the leader → `needs_human_review`,
     `match_method: "clarify"`, reason `ambiguous_match`, with the candidate list.
   - otherwise → `ready_for_ae_review`.

A clarify result carries **no card text and no sources**. `classification.objection_id`
is the empty string, `sources` is `[]`, and `quality.publishable_for_review` is `False`.
The AE picks from the candidates; the picker re-runs with `class_override` set.

### 2.2 The match score is not a probability

`match_score` is `total / (total + 4)`, capped at `0.99`. It is a monotone transform of a
weighted hit count. It has not been fitted against labelled data, so:

- `Classification.score_is_calibrated` is hard-coded `False` on every path.
- `Classification.score_basis` spells out the raw evidence, e.g.
  `text:2x3 + persona:1x2 = 8 (uncalibrated; ...)`.
- `quality.advisory_reasons` always contains `score_is_uncalibrated`.
- The UI renders `Match score 0.60 (keywords)` with the sentence
  "Uncalibrated ranking signal, not a probability." and never a `%`.

If a calibrated number is ever needed, it has to come from a labelled calibration set
and a fitted model, with its own evaluation. It cannot be produced by editing this
constant. See [`docs/READINESS.md`](./READINESS.md).

### 2.3 Quality is measured, not asserted

`ObjectionCopilot._check_card` returns a list of `QualityCheck` records. Every field on
`QualityResult` is derived from running them:

| Check id | What it measures |
|----------|------------------|
| `spoken_length` | word count of `card.spoken` against 25–40 |
| `written_length` | word count of `card.written` against 90–220 |
| `claim_budget` | `len(card.claims)` against the at-most-2 budget |
| `claims_are_single_sentences` | every declared claim is exactly one sentence |
| `discovery_question_is_a_question` | ends with `?` |
| `next_step_is_actionable` | non-empty and not itself a question |
| `no_inline_citations` | no URL inside the spoken or written text |
| `no_control_characters` | no control characters in any card field |
| `non_empty_fields` | spoken, written, question, next step all populated |
| `keyword_coverage` | at least 3 selection keywords, or the card is unreachable |
| `has_pinpoint_locator` | every source locator names an article / annex / chapter / section / point / recital |
| `official_source_urls` | https and an allow-listed EU host |
| `amendment_reference_present` | the card cites Regulation (EU) 2026/1744 explicitly |
| `source_ids_are_not_synthesised` | no `reference_id` impersonates a EUR-Lex identifier |
| `verification_state_recorded` | every source is `verified`, `unverified` or `contested` |
| `channel_primary_matches_request` | the channel-selected primary artefact is the one that was asked for |

A failing check puts its `check_id` in `blocking_reasons`, sets
`publishable_for_review=False`, and downgrades the result to `needs_human_review`.
`measured` carries the raw numbers so a reviewer can see why.

`counsel_status` is `pending` on every card and every source. That surfaces as an
`advisory_reasons` entry, never a hardcoded `publishable_for_review = True`.

## 3. Cards

Cards live in [`orchestrator/objection_copilot/cards.py`](../orchestrator/objection_copilot/cards.py).
Each card carries a spoken script (25–40 words, at most two claims), a written follow-up
(90–220 words), one discovery question, a next step, four keyword vocabularies, and two
source locators. `category` and `title` are pulled from
`orchestrator/evals/taxonomy.json` so the playbook taxonomy stays the single source of
truth for identity; everything else is authored here.

### 3.1 Sources

Each card cites two instruments:

| Instrument | Identifier | URL |
|------------|------------|-----|
| Regulation (EU) 2024/1689 (Artificial Intelligence Act) | OJ L, 2024/1689, 12.7.2024 | `https://eur-lex.europa.eu/eli/reg/2024/1689/oj` |
| Regulation (EU) 2026/1744 (Digital Omnibus on AI) | OJ L, 2026/1744, 24.7.2026 | `https://eur-lex.europa.eu/eli/reg/2026/1744/oj` |

ELI permalinks are used because they are stable across Official Journal editions and
language versions. `reference_id` is derived from the instrument and the provision
(`EU-2024-1689-ART-6-ANNEX-III`). It is **not** a EUR-Lex CELEX number and is never
generated from an objection id — the previous code synthesised `EURLEX-<objection_id>`,
which looked like a citation while pointing at nothing.

`verification` is per source:

- `verified` — the pinpoint was read from the published act. True for every
  Regulation 2024/1689 locator here, and for the 2026/1744 pinpoints confirmed against
  the amending act's own text (for example `Art 1, point (5)`, which replaces Article 4).
- `unverified` — the amending act is real and identified, but the paragraph-level
  pinpoint has not been confirmed against the consolidated post-amendment text. The
  card carries the note "counsel must confirm it before the card is used externally".

An `unverified` pinpoint is not hidden. It is displayed in the UI, counted in
`advisory_reasons`, and asserted by `tests/test_objection_content.py`.

## 4. Pilot surface

| Concern | Where | Notes |
|---------|-------|-------|
| Invite-only auth | `orchestrator/pilot_auth.py` | HMAC-signed session cookie, `HttpOnly`, `SameSite=Strict`, 8h TTL, constant-time compares, per-client rate limiting and lockout. `Secure`/HSTS default on for any pilot-like environment, overridable with `PILOT_SECURE_COOKIES`. |
| CSRF | `orchestrator/web_app.py` | Token HMAC-derived from the session id and never present in the cookie; required on every write; `SameSite=Strict` as a second layer. |
| Tenancy | `orchestrator/pilot_store.py` | Every read and write is filtered by the session email. A second pilot user cannot read another's run. |
| Retention | `orchestrator/pilot_store.py` | `PILOT_RETENTION_DAYS`, purged at startup **and** every `PILOT_MAINTENANCE_INTERVAL_SECONDS`, because a deployment can run for months without restarting. |
| Data-subject rights | `orchestrator/web_app.py` | `GET /v1/account/export` (Art. 15) and `DELETE /v1/account` (Art. 17), both self-scoped to the session email, both audited. |
| Idempotency | `orchestrator/pilot_store.py` | `Idempotency-Key` is required. The claim is a **database** row (`pilot_idempotency`), not a process-local dict, so a retry landing on another instance replays the original run instead of minting a second one. States: new / replay / conflict / pending. |
| Rate limiting | `orchestrator/pilot_auth.py`, `orchestrator/security/limits.py` | Three layers: per-client login lockout (failures only), a process-wide login-failure ceiling, and a per-session write budget. |
| Caller identity | `orchestrator/security/client_id.py` | Socket peer is authoritative. `X-Forwarded-For` is honoured only from a proxy listed in `PILOT_TRUSTED_PROXY_CIDRS`; otherwise every caller behind a proxy shares one bucket. |
| Kill switch | `OBJECTION_COPILOT_ENABLED` | Off in `.env.example` and `render.yaml`; `/readyz` returns 503 and the write path is refused. |
| Headers | `orchestrator/web_app.py` | `default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'` — which is why the UI has no inline script and no inline handlers. |
| Structured logging | `orchestrator/security/logging.py` | Principals are hashed; secrets are never logged; every line is UTC-timestamped. |

## 5. Front end

`web/index.html` + `web/app.js` + `web/styles.css`. No framework, no build step.

- **No inline script, no inline handlers.** The CSP would block them anyway.
- **`textContent` only.** `app.js` never assigns `innerHTML`, `outerHTML`,
  `insertAdjacentHTML`, or `document.write`, and never builds markup in a template
  literal. Every value that came from the API is written into a text node. Objection
  text and card text are attacker-influenced; a text node is the only safe sink.
- **Keyboard-complete.** Every flow — sign in, capture, override, copy, candidate
  pick, history, feedback — is reachable without a mouse. The advertised shortcuts
  (`/ o n c k Ctrl+Enter r ? Esc`) are listed in the help dialog, mirrored as `kbd`
  hints next to their fields, and each one is asserted in
  `tests/test_keyboard_ui.py` by loading the real `app.js` into a DOM shim under Node
  and dispatching real key events.
- **Single-key shortcuts yield to typing.** A shortcut is inert while focus is in an
  `input`, `textarea`, or `select`; those fields are reached with `Tab`.
- **Channel is a product decision, not a display toggle.** `channel: "spoken"` makes the
  spoken script primary and hides the written block; `"written"` does the reverse;
  `"both"` makes the written follow-up primary and keeps the spoken script as the
  secondary block.
- **The no-results state is real.** On 422 `UNSUPPORTED_OBJECTION` the result and empty
  states are hidden, a "No approved card matched" panel is shown with the server's
  message, and every approved category is rendered as a real `<button>`. Focus moves to
  the first one. Choosing a button sets `class_override` and re-runs.

## 6. Packaging

`orchestrator/web_app.py` resolves its asset root as
`Path(__file__).resolve().parents[1] / "web"`, i.e. `<site-packages>/web` in an
installed package. So:

- `web/` is declared a Python package (`web/__init__.py`, docstring only) and its
  `index.html`, `app.js`, and `styles.css` are declared `[tool.setuptools.package-data]`.
- `orchestrator/evals/*.json` is declared package data too. `taxonomy.py` and
  `adversarial.py` read those files at import time, so a wheel without them cannot
  `import orchestrator` at all.
- `integrations` is in the package list; it was previously missing from a wheel.

Verified by building a wheel and importing it from a clean `--target` directory, not by
inspecting the source tree. `tests/test_keyboard_ui.py` asserts the declarations so the
next edit that drops one of them fails in CI.

## 7. Deliberate non-goals

- **No LLM on the Copilot path.** Not "not yet" — it is excluded by design, because a
  card-backed draft that a reviewer can diff is the entire product claim. If a
  generative path is ever added it must be a separate, separately-gated surface.
- **No automated send.** The Copilot produces a CRM note and a draft. It does not
  compose, schedule, or send anything.
- **No classification.** The tool routes to a playbook card. Whether a system is
  high-risk is the deployer's determination with its counsel.
- **No cross-tenant reads, no public routes beyond `/healthz`.**

## 8. Where the evals live

`orchestrator/evals/` builds the objection corpus, the adversarial fixtures, the
taxonomy, the calibration harness, and the gates. The corpus is generated, deterministic,
and split public/private; the held-out labels are never committed. Those modules are
owned separately from the Copilot runtime and are covered by their own tests — see
[`docs/READINESS.md`](./READINESS.md) for which gates are currently open.
