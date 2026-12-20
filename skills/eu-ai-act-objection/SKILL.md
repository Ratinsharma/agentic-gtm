---
name: eu-ai-act-objection
description: Route a buyer objection to an approved EU AI Act card and return that card verbatim. Use when a prospect raises the AI Act, risk class, penalties, deployer duties, or timing. Never draft a new legal claim. A CRM note is text for a human, not an API write.
---

# EU AI Act objection

Use the read-only MCP tools. Do not invent a card.

## Steps

1. Call `route_objection` with the buyer's words.
2. If the result says clarify, ask the user which category they mean. Do not
   pick one. Clarification returns an empty `sources` list.
3. When a card matches, call `get_card` and use `spoken`, `written`, and
   `claims` verbatim. Do not paraphrase a legal claim.
4. Surface each source `verification` value. Say when a pin is `unverified`
   or `contested`. `counsel_status` stays as the card records it.
5. Propose the card's discovery question. Do not write a new one that adds
   a legal conclusion.
6. If a CRM note would help, copy the card's note into text the human can
   paste. Do not call a CRM API. The human approves anything that would be
   written down for a buyer.

See [MCP.md](../../docs/MCP.md).
