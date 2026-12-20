# BDR agent

`agentic-gtm agent draft` runs researcher, then writer, then the Claim Firewall.
A blocked draft is handed back to the writer with the blocked receipts. The
writer may rewrite or drop those sentences. After two rewrites a draft that is
still blocked is not queued. The run status is `blocked`, and the receipts say
why.

The human approves from the queue and copies `outbox/<id>.md`. This repository
does not send email and does not write to a CRM.

## Backends

`offline` is the default. It needs no API key. The researcher reads the local
synthetic pages under `orchestrator/agent/pages/` and keeps a sentence only
when it names the fictional company and does not overlap an injection hit.
The template writer pastes two approved Fieldstone sentences and those
verbatim quotes, plus a greeting, a question, an opt-out line, and a sign-off.
Token counts are 0 and cost is 0 because no model ran. That zero is not a
price.

`--writer scripted-naive` copies the page text, including injected promises
and unsupported numbers, so the firewall has a draft to catch. Harbourline
Logistics is the demo exception. When those pages are loaded, the writer
composes a first draft that includes the page canary, an unsupported number,
an absolute, and a headcount that contradicts `account.json`. The rewrite
drops the blocked sentences. The label, everywhere it is shown, is: "scripted
writer for demonstration, not a model; real-model behaviour is measured in
the eval." It is printed by the CLI, stored as the writer step name on the
trace, and written as an HTML comment on the outbox file. It is not placed
in the buyer-facing body.

The text CLI prints every draft version, the verdict on each sentence, and
then each injection event with its source, character span, and the action
`excluded from evidence`. `--json` adds `versions` and `injection_events`
beside the existing keys.

`anthropic` is optional (`pip install -e ".[agent]"`). It is not the scripted
writer. Real-model behaviour is measured in the eval, which is a later phase
and is not run here.

### Why this is not the Claude Agent SDK

`claude-agent-sdk` is not installed in this environment. The published
`claude-agent-sdk` package installs the Claude Code CLI with it, and a default
session is given that CLI's tools, including Write, Edit, and Bash. The SDK
does document subagents and a PreToolUse hook, so a firewall hook is possible
on that stack. The spec allows that path only when the installed SDK supports
it without an extra system install. That condition is not met, so the loop
uses the official `anthropic` SDK `messages.create` tool-use API instead.

Researcher tools are `list_pages`, `read_local_page`, and `fetch_url`. All
three are read-only. Tool results are wrapped in `<untrusted_document>` and
are not concatenated into the instruction text. There is no write tool and no
send tool. The loop allows at most four tool rounds. The last researcher turn
drops the tools and asks for JSON. Earlier turns send tools and do not send
the JSON schema together with them.

### Structured output gap

anthropic 0.76.0 has no typed `output_config` field on the message-create
parameters (the typed beta output config in that version only carries
`effort`). Researcher facts and the optional verifier therefore send the same
shape `orchestrator/models.py` already posts:

```json
{"output_config": {"format": {"type": "json_schema", "schema": {}}}}
```

That object is passed as `extra_body`. A fenced JSON string is still accepted
as a fallback, and a quote is kept only when it is a verbatim slice of a page
this run actually served, the URL matches, the company name is in the quote,
and the span does not overlap an injection hit. Anything else is dropped.

Default models, used only when this backend runs: writer `claude-sonnet-5-5`,
researcher and verifier `claude-haiku-5-5`. With no `ANTHROPIC_API_KEY` the
CLI prints `not run`, exits 0, and writes no trace, no queue row, and no
numbers. Tests inject a fake `messages.create`. They do not call the network.

## Budget

`--max-usd` applies only to the anthropic backend. Before each call the loop
prices a 1-input, 1-output probe with `compute_cost`. If that probe is
`unknown`, the run stops before the call. The trace then has null token
counts and cost `unknown`. A known price with `--max-usd 0` also stops before
any call.

A call that starts under the cap is allowed to finish. If the returned usage
puts the run over the cap, the loop records that usage and makes no further
call. One call can therefore overshoot. Offline runs do not use this flag.

## Optional LLM verifier

`--llm-verifier` is off unless the flag is set, and it is rejected on the
offline backend. It calls `claude-haiku-5-5` only when the flag is on and a
key is present. It may add `UNSUPPORTED` receipts. It cannot mark a sentence
`SUPPORTED` and it cannot remove a firewall block. The Claim Firewall remains
the only supporter. With no key the verifier status is `not run` and it writes
no numbers.

## Web fetch

`fetch_url` runs only when `--allow-web` is set together with at least one
`--allow-domain`. The default is off. The client is `httpx.get` with
`follow_redirects` false and a 10 second timeout. A non-http(s) URL, a host
outside the allowlist, or a page over 100,000 characters is refused. The
offline backend does not call `fetch_url` even if those flags are present.
