# Legal working papers — DRAFT, NOT APPROVED

> **Every document in this directory is a DRAFT and requires qualified counsel review.** None of them records a legal conclusion, a legal opinion, or a counsel sign-off. **This is not legal advice, and nothing in this directory is approved.** Nothing here may be published, sent to a customer, or relied on to decide whether an activity may lawfully be carried out, until a qualified lawyer has reviewed it and signed it off in the [counsel decision log](COUNSEL-DECISION-LOG.md).

These are drafting templates and registers. They exist so that counsel has a structured starting point and so that every open legal question is visible instead of buried in a playbook. They deliberately contain **no** answers: every legal position is a blank field, a question, or an explicit `UNVERIFIED` marker.

## Contents

| Document | What it is | When it is needed | Counsel decision |
|---------|-----------|-------------------|------------------|
| [COUNSEL-DECISION-LOG.md](COUNSEL-DECISION-LOG.md) | The register of every legal question this repo has raised, and every decision counsel has made about it. `counsel_status` changes happen **here and nowhere else**. | Before any customer-facing use of a playbook, card, claim, or template | The log itself |
| [LIA-TEMPLATE.md](LIA-TEMPLATE.md) | Legitimate Interests Assessment template for the proposed Art 6(1)(f) position behind the Ireland outbound motion. | Before any outbound send | `CD-003` |
| [DPIA-ASSESSMENT.md](DPIA-ASSESSMENT.md) | GDPR Art 35 DPIA: screening questions and a full assessment skeleton. | Before pilot data is collected; re-run when the use case changes | `CD-008` |
| [ART-30-RECORD.md](ART-30-RECORD.md) | Article 30 record of processing activities, per processing purpose. | Before pilot data is collected | `CD-007` |
| [PROCESSOR-TRANSFER-REGISTER.md](PROCESSOR-TRANSFER-REGISTER.md) | Processor, subprocessor, hosting location, and international-transfer register. | Before pilot data is collected; re-check on every vendor change | `CD-007` |
| [BREACH-NOTIFICATION-PROCEDURE.md](BREACH-NOTIFICATION-PROCEDURE.md) | Personal-data breach assessment and notification procedure outline, including the Art 33 clock. | Before the pilot accepts real personal data | `CD-007` |
| [DSR-ERASURE-PROCEDURE.md](DSR-ERASURE-PROCEDURE.md) | Data-subject request, objection, and erasure procedure, with the suppression-list exception handled explicitly. | Before the first privacy request is received | `CD-002` |

## Rules for anything in this directory

1. **Never invent a conclusion.** No line may assert that an activity may lawfully be carried out, that a lawful basis is valid, that a DPIA applies (or that it does not), or that a penalty will or will not follow. State the question, the candidate positions, and who must decide.
2. **Never invent a party.** Controller identity, address, DPO, vendors, and hosting locations are `[PLACEHOLDER]` until counsel and the business confirm them. A placeholder must never be filled in with a guess.
3. **`UNVERIFIED` means unverified.** Where the repo's own research is unverified (the Art 55 compute threshold, the Art 53(2) open-source conditions, the Irish Art 70 designation instrument, the Art 99 adjustment and cap questions), the documents here say `UNVERIFIED` and point at the [counsel decision log](COUNSEL-DECISION-LOG.md). Do not upgrade an `UNVERIFIED` to a fact without a source.
4. **Approval is recorded, not implied.** A `counsel_status: pending` in code, a card, or a playbook stays `pending` until a `CD-###` row in the log records the decision, the lawyer, and the date. Passing a live drill, running a test, or shipping a release does not clear it.
5. **Re-review on change.** Every document carries a review-by date. A past review-by date means the document is stale and must not be relied on.

## Relationship to the rest of the repo

- [../playbooks/CLAIM-REGISTER.md](../playbooks/CLAIM-REGISTER.md) — every claim with status, owner, review-by date, and a `counsel decision ref` pointing into this directory.
- [../playbooks/README.md](../playbooks/README.md) — playbook status vocabulary; `Active` requires a recorded decision here.
- `orchestrator/compliance_checker.py` — emits `legal_notice`, `as_of`, `counsel_status`, `sources`, and `requires_counsel_review`, and never returns a compliance verdict.
- `orchestrator/ireland_ai_act.py` — provisional authority roster; no entry is verified as a designated authority.
- [../enablement/certification/live-drill-rubric.md](../enablement/certification/live-drill-rubric.md) — drills responses, not legal correctness; a passing drill is never evidence of counsel approval.
- `python benchmarks/objection-copilot/build_counsel_package.py --output <dir-outside-the-repo>` — builds the per-card review bundle (exact claims, transcribed excerpts, open counsel rows, claim register) outside the repository. It approves nothing; approval is recorded only in the decision log.
