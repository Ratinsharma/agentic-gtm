# Troubleshooting

> As-of: 2026-09-27. Most pilot problems are one of four things: the app is switched
> off, auth is not configured, the answer was honestly withheld, or the environment is
> missing. Work down the list in order.

## Quick diagnostic

```bash
curl -s http://127.0.0.1:8080/readyz
```

Use `/readyz`, not `/healthz`. `/healthz` is liveness only and always returns
`200 {"status": "ok"}` when the process is up — including when authentication is
unconfigured and the copilot is switched off, which is precisely the state you
are usually trying to diagnose.

| Response | Meaning | Fix |
|----------|---------|-----|
| `{"status": "ready", "checks": {...all true}}` | The service can actually serve pilot traffic. | Continue below. |
| `{"status": "not_ready", ...}` with HTTP 503 | Read `checks`: `copilot_enabled: false` means the kill switch is off; `auth_configured: false` means the access code or session secret is missing or weak; `store_reachable: false` means the database is unreachable. | The matching section below. |
| Connection refused | Not running, or bound to the wrong interface. | See [The app will not start](#the-app-will-not-start). |

Then sign in with the values in `.env`. If login succeeds but no draft appears, the
cause is almost always [The Copilot returned no draft](#the-copilot-returned-no-draft).

---

## Setup gates

### The app is disabled

**Symptom:** `/readyz` returns 503 with `"copilot_enabled": false`, and `POST /v1/objections`
returns 503 `COPILOT_DISABLED`.

**Why:** the kill switch is on. This is the default and it is meant to stay on until
counsel approves the controller identity, the privacy notice, the channel rules, and the
compliance representations. See [`docs/READINESS.md`](./READINESS.md).

**Fix (local only):** set the flag in `.env`:

```
OBJECTION_COPILOT_ENABLED=true
```

`render.yaml` also pins it to `"false"`. Turning it on in production is a counsel-gated
decision, not a deployment detail — do not change `render.yaml` to get past a local
test.

### Login returns "Pilot authentication is not configured"

**Symptom:** `POST /v1/auth/login` returns 401 with that message.

**Why:** `PilotAuth.configured()` requires both `PILOT_ACCESS_CODE` and
`SESSION_SECRET`. A missing or empty value in either fails the check.

**Fix:** set both in `.env`, and make `SESSION_SECRET` a long random value, not a word:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The app calls `load_dotenv()` at import, so restart it after editing `.env`.

### Login returns "This email is not on the pilot allowlist"

**Why:** `PILOT_EMAILS` is a comma-separated allowlist. The comparison is on the
casefolded address, but the address still has to be listed exactly.

**Fix:** `PILOT_EMAILS=ae-one@example.com,ae-two@example.com`. An empty `PILOT_EMAILS`
disables the allowlist check, which is fine locally and wrong for a pilot.

### Login returns 429

**Why:** per-IP rate limiting and lockout on repeated failures.

**Fix:** wait out the lockout window, or restart the process. Do not raise the limit to
get through it; the limit is the control.

### "Invalid pilot access code"

`PILOT_ACCESS_CODE` is compared with `hmac.compare_digest`, so it must match byte for
byte. Watch for a trailing space or a Windows line ending copied out of an editor.

---

## Runtime

### The app will not start

| Message | Cause | Fix |
|---------|-------|-----|
| `DATABASE_URL requires asyncpg` | `DATABASE_URL` is set but `asyncpg` is not installed. | `pip install -e .` (or `pip install -r requirements.txt`). |
| `Address already in use` | Port 8080 is taken. | PowerShell: `=8081; agentic-gtm-copilot`. Bash/zsh: `PORT=8081 agentic-gtm-copilot`. cmd.exe: `set PORT=8081 && agentic-gtm-copilot`. |
| `PermissionError` on `/` in a wheel install | Static assets were not installed. | Reinstall; the assets ship as `web` package data. If you are running from a source checkout, `web/` must be next to `orchestrator/`. |
| `FileNotFoundError: taxonomy.json` in a wheel install | Eval data was not installed. | Reinstall. `orchestrator/evals/*.json` is package data, not code. |

### The UI loads but is blank / unstyled

Check that `GET /` returns 200 and `GET /app.js` returns 200. Both are served from
`<site-packages>/web`. In a source checkout, `web/index.html` must sit next to the
`orchestrator/` directory, because that is how `web_app.py` resolves `WEB_ROOT`.

### `403 CSRF_INVALID` on a write

The write path needs both a valid session cookie and a matching `X-CSRF-Token`. The
token comes from the login response and is refreshed on every login. If you are calling
the API by hand, read `csrf_token` out of the `POST /v1/auth/login` body and send it as
`X-CSRF-Token`.

### `400 IDEMPOTENCY_REQUIRED`

`POST /v1/objections` needs an `Idempotency-Key` header. Generate a new UUID per
attempt; reusing one with a different body returns `409 IDEMPOTENCY_CONFLICT` and
reusing one with the same body returns the original run with
`Idempotent-Replay: true`.

### `401 UNAUTHORIZED` on a run you just created

Every read is filtered by the session email. A run created by `ae-one@` is not
readable by `ae-two@`, and not readable after logging out. This is tenant isolation
working, not a bug.

### Runs disappear after a day

`PILOT_RETENTION_DAYS` (default 30) purges at startup and in-memory runs only live for
the process. If `DATABASE_URL` is unset, nothing persists across a restart.

---

## Product behaviour

### The Copilot returned no draft

Two different states produce "no draft", and they are not the same thing.

**1. 422 `UNSUPPORTED_OBJECTION`** — the objection text matched no approved card at all.
The UI shows the "No approved card matched" panel with every approved category as a
button. Pick the right one; the picker re-runs with `class_override` set.

**2. 202 `needs_human_review` with `match_method: "clarify"`** — there was some evidence,
but not enough, or not enough to separate two cards. The response carries a
`clarification` block with `reason` (`weak_match` or `ambiguous_match`), a question, and
the candidate list. No card text and no sources are released. This is the product
working: one keyword hit on a legal-adjacent question is not enough to hand an AE a
draft.

Both are covered in [`orchestrator/objection_copilot/service.py`](../orchestrator/objection_copilot/service.py).
The thresholds are `MIN_STRONG_SCORE = 4` and `AMBIGUITY_MARGIN = 2`. If a legitimate
objection keeps clarifying, the fix is a keyword in `cards.py`, not a lower threshold.

### The score is not a percentage

`match_score` is an uncalibrated ranking signal, not a probability, and the UI says so.
`score_is_calibrated` is `False` on every result by design. See
[`docs/ARCHITECTURE.md`](./ARCHITECTURE.md#22-the-match-score-is-not-a-probability).

### A draft appeared but the wrong one

1. Check `score_basis` in the result — it shows the raw weighted evidence.
2. Use the **Category override** field (shortcut `k`) to pin the card and re-run.
   The override is honoured exactly; an unknown id is rejected rather than approximated.
3. Then fix the keyword that mis-fired in `cards.py` so the next AE does not have to.

### The source shows "Pinpoint: unverified"

That is deliberate. It means the amending act (Regulation (EU) 2026/1744) is real and
identified, but that paragraph-level pinpoint has not been confirmed against the
consolidated post-amendment text. Counsel has to confirm it before the card is used
externally. Every `unverified` pinpoint also appears in `quality.advisory_reasons`.

### The category dropdown is empty

`GET /v1/catalog` failed. The field hint says so (`Categories unavailable: ...`). The
copilot still works; the override picker just has nothing to list. Check the session is
valid and that you are not rate-limited.

### The written block disappeared

Channel behaviour. With **Spoken only** selected the written follow-up is hidden; with
**Written only** the spoken script is hidden. With **Spoken and written** the written
follow-up is primary and the spoken script stays as the secondary block.

---

## Keyboard

| Key | Action | Notes |
|-----|--------|-------|
| <kbd>/</kbd> | Focus the objection input | Inert while typing in a field |
| <kbd>o</kbd> | Focus what the product does | Inert while typing in a field |
| <kbd>n</kbd> | Focus the desired next step | Inert while typing in a field |
| <kbd>c</kbd> | Focus the response format | Inert while typing in a field |
| <kbd>k</kbd> | Focus the category override | Inert while typing in a field |
| <kbd>Ctrl</kbd>+<kbd>Enter</kbd> | Prepare the response | The advertised submit shortcut |
| <kbd>r</kbd> | Reload recent objections | Inert while typing in a field |
| <kbd>?</kbd> | Open the shortcut list | |
| <kbd>Esc</kbd> | Close the dialog | |

A single-key shortcut never steals a keystroke from an `input`, `textarea`, or `select`.
If a shortcut "does nothing", you are probably focused in a field — press `Tab` to
leave it, or `Esc` first. The whole flow is mouse-free, and
`tests/test_keyboard_ui.py` asserts every row of this table by dispatching real key
events at `web/app.js`.

---

## Development

### `pytest` is slow or hangs on the async tests

`pyproject.toml` sets `asyncio_mode = "auto"`. If you installed without the `dev` extra,
`pytest-asyncio` is missing and the async tests are skipped rather than run. Install
with `pip install -e ".[dev]"`.

### `mypy orchestrator` is clean but `mypy .` is not

`mypy orchestrator` is the CI gate. `benchmarks/` and `tests/` are not typed to the same
standard.

### `ruff check .` reports the whole repo but the blocking gate passes

The CI blocking gate is `ruff check orchestrator tests --select=E9,F63,F7,F82`
(syntax errors and undefined names). The full `ruff check .` run is informational.

### The link checker fails on a new doc

`.github/scripts/check_links.py` only checks **relative** Markdown links that resolve on
disk. It ignores `http(s)://`, `mailto:`, bare anchors, and anything inside fenced code
blocks. It is deterministic and needs no network.

### `node` is not installed

`tests/test_keyboard_ui.py` layers 1 and 2 (static structure and rendering rules) run
anywhere; the behavioural layer that loads `web/app.js` skips without `node`. Install
Node to run the full UI suite.

---

## When you cannot fix it

Take the `run_id` from the result, the `X-Request-ID` from the response headers, and the
`request_id` in an error body, and raise it. Those three identify the run in the store
without carrying any objection text. **Do not** paste the objection text, a session
cookie, an access code, or a `SESSION_SECRET` into an issue — see [`SECURITY.md`](../SECURITY.md).
