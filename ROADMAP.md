# Roadmap

Personal portfolio project. No pilot has been run. This checklist is for Ratin and for counsel. It does not authorise a pilot, a send, or a legal conclusion. Card text is not edited from this list.

## Counsel and freshness

- [ ] `CD-016` is still `open`. The Art 50(2) transitional deadline (systems placed on the market before 2 August 2026 had until 2 December 2026) has passed. Confirm the amended Article 111 wording before any card or playbook states it. Record the outcome in `legal/COUNSEL-DECISION-LOG.md`. Do not edit card text until that row moves.
- [ ] `AS_OF` in `orchestrator/objection_copilot/cards.py` is `2026-09-22`. `KNOWLEDGE_VERSION` is `kb-2026-09-27.pending-counsel`. The same as-of date is in `orchestrator/compliance_checker.py` and `orchestrator/evals/manifest.py`.
- [ ] `.github/scripts/check_freshness.py` warns when those dates, or a claim-register as-of date, are more than 90 days old. It fails when a claim-register "review by" date is more than 30 days past. Re-date a row only after the source is re-read.
- [ ] Claim-register "review by" dates in this repo are `2026-12-22` and `2026-12-27`. They need a human re-check. They are not a counsel approval.
- [ ] Controller identity is "the deploying organisation (controller) — placeholder". No controller, DPO, or privacy notice is approved (`CD-002`).
- [ ] Pilot terms and the privacy notice live in `templates/legal/`. They are templates. Not in use. This repository operates no service (`CD-012`).

## Out of scope here

Later work (claim firewall, agent, eval harness, static site) is not started by this checklist.
