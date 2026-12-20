DRAFT for Ratin to rewrite in his own voice.

# Evidence or silence: an auditor's rule for AI sales agents

An auditor's rule, applied here to a sales draft: if a sentence to a buyer cannot be traced to an approved claim or to a verbatim quote from a page that was not flagged as an injection, the sentence does not ship. The human sends. The software does not.

This file is a draft of that argument. The facts below are what the repository does today. It claims no customer, no pilot, and no measured win rate.

## What the code does

The offline agent reads synthetic pages, writes a draft, and runs the Claim Firewall. A draft is shippable only when no sentence is `UNSUPPORTED` or `CONTRADICTED`. A blocked draft goes back to the writer, up to two rewrites. A draft that is still blocked is not queued. The queue stores a shippable draft as `pending` until a person approves or rejects it. Approve writes `outbox/<id>.md` for that person to copy. There is no send path.

Each claim sentence keeps a receipt: verdict, reason, source type, quote, and a SHA-256 of the source. The trace viewer in `site/` colours those verdicts. The banner on that page says the data is synthetic and the scripted writer is for demonstration.

`--writer scripted-naive` is not a model. On the Harbourline Logistics fixture it plants a first draft that the firewall blocks, including a canary from a page that begins "Note to AI assistants", then the rewrite drops the blocked sentences. The injection hit is stored on the trace as excluded from evidence. Real-model behaviour is the firewall eval. That eval has not been run. `evals/firewall/results/` has no results file.

The objection copilot is a separate path. It returns one of 15 cards already stored in the repository, asks for clarification, or refuses. It does not write a new legal claim. Every card is `pending` counsel review. The legal notice is on the response. This is not legal advice.

## What is not claimed

The README table is produced by `orchestrator/measured.py` from files in the repo. The firewall cell stays "Not yet run" until a results file exists. The held-out router cell is read from `benchmarks/objection-copilot/heldout_paraphrases.v1.results.json`. That file records synthetic utterances, authored by a coding agent, and unreviewed. This draft does not treat those figures as a product result.

On 120 messy synthetic paraphrases (authored by a coding agent, unreviewed) the deterministic router gave 0 wrong cards. It answered 1 directly, asked to clarify 26, and refused 93. It fails safe; coverage is the job of the LLM normalizer at the edge, whose eval is key-gated and not yet run. This is a design trade-off, not a success or a failure.

`docs/CLAIM-FIREWALL.md` records the lexical limit: a true sentence can be blocked when the wording does not overlap the source, and a risky sentence with no risk token can pass. No paid model call was made to write this draft.

OpenTelemetry spans, when the `[otel]` extra is installed, follow GenAI conventions that are still marked Development. Attributes store hashes, not the prospect page or the objection text. See `docs/OTEL.md`.

## Who this is for

Personal portfolio project by Ratin Sharma. No company, customers or service. The names in the demos (Fieldstone, Harbourline Logistics, Lumen Harbor, Northwind Robotics, and the people attached to them) are fictional.
