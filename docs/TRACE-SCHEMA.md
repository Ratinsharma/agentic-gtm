# Run trace

Each agent run writes one JSON document to `runs/<run_id>/trace.json`.
Generated runs are gitignored. Demo traces that are meant to be committed live
under `runs/demos/`.

The document is checked against [trace.schema.json](trace.schema.json) before
it is written. `orchestrator.agent.trace.write_trace` refuses a `run_id` that
would leave the runs directory.

## Fields

| Field | Contents |
| --- | --- |
| `run_id` | Stable id, used as the directory name |
| `created_at` | Timestamp string supplied by the caller |
| `steps` | Ordered steps: `step_id`, `name`, `status` |
| `tool_calls` | Read-only tool name, status, optional `args_sha256` |
| `facts` | Research facts: id, quote, source URL, SHA-256 of the page, optional entity, attribute, quote span, injection flag |
| `drafts` | Draft versions: `version`, `text`, `status` (`draft`, `SHIPPABLE`, or `BLOCKED`), and `receipts` for that version (same shape as `claims`) |
| `claims` | One Claim Firewall receipt per claim sentence. Shape in the schema `$defs/receipt` |
| `injection_events` | Hits from the injection guard: pattern id, span, excerpt, source, optional `decoded_from` |
| `approval_state` | `not_queued`, `pending`, `approved`, `rejected`, or `blocked` |
| `model_ids` | Map of role to model id. Empty when no model ran |
| `token_usage` | `input_tokens`, `output_tokens`, optional `cache_read_tokens`. Null when unknown |
| `cost` | A number, or the string `unknown` when no verified price applies |

The trace stores quotes that the firewall used. It does not store API keys.
`agentic-gtm agent draft` writes one trace per run. `approval_state` is
`pending` when the draft is in the approval queue, and `blocked` when the
firewall still blocks it after two rewrites. A blocked draft is not queued.

A receipt's `source_sha256` is the approved claim text when the source is a
pack, and the whole fetched page when the source is research. `quote_char_span`
is `[start, end)` inside that quote's own text for a pack claim (so it starts
at 0) and inside the page for a research quote.
