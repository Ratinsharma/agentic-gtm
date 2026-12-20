# How I would use this

A week of BDR work, mapped onto files that already exist in this repository.
This is a plan. It is not a report of meetings booked, replies received, or
pipeline created. No pilot has been run.

The shape of the week is inspired by Anthropic's note on how their business
development team uses Claude for inbound and outbound, published 2026-08-07:
<https://claude.com/blog/how-anthropics-business-development-team-uses-claude-to-run-inbound-and-outbound-at-scale>.
This page does not restate that post.

| Day | What I would do | Repo asset |
| --- | --- | --- |
| Monday | Read the fictional account pages and keep only sentences the researcher can quote. | `orchestrator/agent/pages/`, [AGENT.md](AGENT.md) |
| Tuesday | Draft outbound from approved Fieldstone sentences plus those quotes. Every note carries an opt-out line (`Please tell me if you want no further notes.`). The firewall blocks the draft if a sentence is unsupported. I copy an approved file. Nothing in the repo sends it. | [CLAIM-FIREWALL.md](CLAIM-FIREWALL.md), `agentic-gtm drafts approve` |
| Wednesday | On a live objection, route to an approved card and say the card text verbatim. If the copilot says clarify, I ask. Unverified or contested pins stay visible. I do not draft a new legal claim. | [MCP.md](MCP.md), `skills/eu-ai-act-objection/SKILL.md` |
| Thursday | Practice the call against the live-drill rubric before changing any talk track. | [live-drill-rubric.md](../enablement/certification/live-drill-rubric.md) |
| Friday | Review the queue. Approve writes `outbox/<id>.md` for me to copy. Reject needs a reason. A CRM note, when I write one, is text for a person. It is not an API write. | `orchestrator/agent/queue.py`, `skills/evidence-or-silence/SKILL.md` |
