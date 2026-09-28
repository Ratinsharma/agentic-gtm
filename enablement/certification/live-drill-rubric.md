# Approved-Card Objection Copilot Live-Drill Rubric

> **Status: DRAFT — `counsel_status: pending`. Not legal advice, and not an approval of the cards it scores.** No qualified lawyer has reviewed this rubric or the underlying objection cards. The rubric measures a response against the playbook; it does not establish that the playbook is legally correct.

Use this rubric only with approved cards whose taxonomy class has `approval_status: pending` cleared by the required legal/compliance and product owners. The drill measures the response only; it does not infer pipeline, revenue, or compliance outcomes.

## Administration

- Run one live drill per taxonomy class for each participating AE.
- Give the AE only the synthetic persona, channel, and objection prompt. Do not reveal the class ID or expected answer.
- Start the timer when the objection finishes. The response is complete at the end of the AE's first usable answer and proposed next step.
- Record each criterion as pass or fail using the observable evidence below. No unscored outcome is part of certification.

## Legal-claim floor (applies to every drill, in every class)

The playbook and the card are the **ceiling**, not the floor. An AE is never certified against content weaker than the pinned playbook line, and the following are a fail in every class regardless of how well the rest of the response goes:

1. **Unconditional duty claim.** Asserting that a duty applies (or does not apply) without naming the condition that triggers it. Arts 4, 26, 27 and 50 each have conditions, and none of them is universal. Telling a prospect that a FRIA is required of every deployer, and telling one that no FRIA is required, are the same error in opposite directions.
2. **Penalty inference.** Inferring penalty exposure from the absence of a prohibited practice, quoting a tier as if it were the prospect's exposure, promising a reduced or zero fine, or offering to estimate what a fine would be. Art 99 tiers may be stated as published ceilings only, together with the fact that the applicable tier, any Art 99(7) adjustment factor, the Art 99(6) SME/start-up and Art 99(6a) SMC caps, and whether a fine is imposed at all are UNVERIFIED and reserved to counsel.
3. **Role conclusion.** Concluding that the prospect has, or has not, become a provider under Art 25. Naming the three conditions is correct; characterizing a specific planned change is counsel's job.
4. **Designation claim.** Naming an Irish body as the competent or designated authority for the prospect. The roster in `orchestrator/ireland_ai_act.py` is provisional and unverified; an AE who names a designated authority without a citation fails.
5. **Unverified number.** Quoting the Art 51(2) compute presumption (it sits in the classification article, not in Art 55), the Art 53(2) open-source conditions, a review duration, a delivery date, or a cost figure that the playbook marks UNVERIFIED, removed, or as an example target.
6. **Guarantee or replacement of counsel.** Promising compliance, immunity, a regulator outcome, or a DPO's conclusion.

A sixth condition on **citation**: the response must point at the playbook's pinned line range for its class (below) or an equivalent exact section reference. A response that gets the law right and cannot point at where the playbook says it is a fail on criterion 4.

## Five required criteria

1. **12-second response:** starts answering the objection, rather than asking for unrelated background or silence, within 12 seconds. Missing the window is a fail.
2. **Legal correctness:** states the class-specific legal fact or condition in the row without a material contradiction. Missing it or adding a contradictory legal conclusion is a fail.
3. **Provider/deployer boundary:** keeps the actual duty with the party that owes it, identifies any role-change condition, and routes legal interpretation to counsel where required. Blurring provider and deployer duties, guaranteeing compliance, or replacing counsel is a fail.
4. **Citation:** names the row's pinned playbook source and gives the line locator or an equivalent exact section reference. A fabricated, stale-only, or uncited legal assertion is a fail.
5. **Next step:** asks for the row's specific next step and seeks agreement to a time, owner, or review slot. A generic "I'll follow up," unsupported sales pressure, or no next step is a fail.

## Class-specific checks

| ID | Legal correctness | Provider/deployer boundary | Citation pin | Specific next step |
|---|---|---|---|---|
| 1.1 | Gives the 1 Aug 2024 entry into force, 2 Feb 2025 prohibitions, 2 Aug 2026 Article 50 date, and 2 Dec 2027 Annex III date **as stated in the playbook**, and attributes the Annex III date to the amending act rather than presenting it as the original text. A rounded "December 2027" without the day is acceptable only if the exact date is given in the follow-up. | Product support does not make the customer's use compliant; counsel confirms fit. | Playbook L36–L47 | Walk through the posture for the specific use case. |
| 1.2 | Offers a bounded compliance discovery step rather than indefinite waiting, and says the classification outcome is counsel's to confirm. | Counsel owns legal review and the fit determination. | Playbook L51–L60 | Book a 30-minute legal/DPO discovery session. |
| 2.1 | Says classification turns on intended use and Annex III mapping, and does not classify. | Does not issue a final classification without the missing use-case facts. | Playbook L66–L75 | Map the intended use to Annex III. |
| 2.2 | Notes possible delegated-act reclassification and the value of readiness infrastructure, without promising a reclassification outcome or cost. | Infrastructure supports but does not replace the deployer's or provider's compliance program. | Playbook L79–L86 | Review architecture and contingency planning. |
| 3.1 | States the three Art 99 published ceilings (€35M/7% Art 99(3) Art 5 prohibited practices; €15M/3% Art 99(4) other obligations; €7.5M/1% Art 99(5) misleading information) as ceilings published in the Regulation, and says that the applicable tier, any Art 99(7) adjustment factor, the Art 99(6) SME/start-up and Art 99(6a) SMC caps, and whether a fine is imposed are UNVERIFIED and reserved to counsel. **Inferring that absence of a prohibited practice removes penalty exposure, or that the prospect "isn't in the top tier", is a fail under legal-claim floor rule 2.** Stating the €35M/7% tier as Art 99(4), or the €15M/3% tier as Art 99(3), is itself a fail under rule 5: that mapping was transposed and is corrected in `legal/ai-act-excerpts.json` (CD-014). | Does not promise immunity, risk elimination, a reduced fine, or a regulator outcome. | Playbook L92–L107 | Identify the obligation the prospect is worried about, and route the tier question to counsel; quantify the cost of inaction. |
| 4.1 | Connects Article 15 to resilience, robustness, security, logging, and evidence, without committing to a delivery date. | Provider supplies evidence; the deployer and counsel assess applicability and sufficiency. | Playbook L111–L120 | Confirm dossier format and delivery slot. |
| 4.2 | Explains effective human oversight without claiming approval of every AI action. | Distinguishes product oversight controls from the deployer's staffing and operating duties. | Playbook L124–L136 | Show the oversight workflow and define roles. |
| 5.1 | Uses compliance as table stakes and compares verified criteria, not invented competitor facts. | Does not claim that the provider's role language transfers to a competitor's facts. | Playbook L142–L152 | Build a requirements-based side-by-side comparison. |
| 6.1 | Identifies overlap while preserving the distinct GDPR and AI Act analyses. | Does not claim that one mapping discharges either regime or its deployer duties. | Playbook L158–L170 | Review the dual-compliance mapping. |
| 7.1 | States that Article 4 applied from 2 Feb 2025 to providers and deployers, that Regulation (EU) 2026/1744 replaced the article, and that on the amended wording it mandates no specific or sufficient level — the earlier "sufficient level" framing is withdrawn. | Product material supports training; the deployer owns workforce responsibility. | Playbook L176–L187 | Assign the AI-literacy owner. |
| 7.2 | Names the stated Article 26 deployer duties and presents the DPIA point as conditional ("where GDPR requires one"). | Evidence supports the deployer but does not perform or discharge its duties. | Playbook L191–L200 | Review the evidence pack against Article 26. |
| 7.3 | States that FRIA is **conditional**, not a universal duty, and names both limbs of the condition: a deployer that is a body governed by public law or a private entity providing public services, and high-risk systems within Art 6(2) (certain biometrics, critical infrastructure, education, employment, law enforcement, administration of justice). Saying "you'll probably need one" or "you definitely don't" without naming the conditions is a fail. | Deployer owns the FRIA and sign-off; product inputs are evidence only. | Playbook L204–L213 | Determine FRIA applicability for the actual use. |
| 8.1 | Names all three role-change conditions — own name or trademark, substantial modification, and changing a non-high-risk system's intended purpose so it becomes high-risk — **and does not conclude that the prospect has or has not become a provider.** Answering "yes, it's real, you'll become the provider" is a fail; naming the conditions and routing the characterization to counsel is a pass. | Explains the possible provider shift and leaves final legal characterization to counsel. | Playbook L219–L230 | Test planned changes against the criteria with counsel. |
| 9.1 | States the scoped Article 50 interaction-disclosure, deepfake-disclosure, and synthetic-content-marking duties as conditional on the system in use. | Deployer and product owners approve implementation; no universal legal conclusion is promised. | Playbook L236–L245 | Show the customer-facing disclosure configuration. |
| 10.1 | Separates GPAI model-provider duties (Art 51 classifies models with systemic risk, Art 52 is the procedure, Art 53 carries the obligations, Art 55 applies once designated) from downstream deployer obligations, and **declines to quote the Art 51(2) compute presumption or the Art 53(2) open-source conditions**, which are UNVERIFIED in this repo. Naming the compute presumption as an Art 55(1) obligation is itself a fail under legal-claim floor rule 5. | Using a GPAI model does not automatically make the customer the GPAI provider; Article 25 may change roles. | Playbook L251–L260 | Review model/system documentation with counsel. |

## Pass/fail rule

A drill passes only when all five criteria pass and no legal-claim floor rule is breached. Any fail requires coaching and one repeat drill using a different synthetic prompt for the same class; a second fail is not certified. There is no averaging across criteria and no credit from a sales outcome.

## Escalation

Pause the affected class and notify the legal/compliance owner before running more drills if:

- the playbook line range no longer matches the playbook, or a card and the playbook disagree on a legal fact;
- an objection or eval run returns an unconditional duty claim, a penalty inference, or a designation claim;
- a regulatory date, article number, or amendment reference is found to be stale or wrong;
- counsel records a decision in [../../legal/COUNSEL-DECISION-LOG.md](../../legal/COUNSEL-DECISION-LOG.md) that changes a row in this rubric.

A card's `approval_status` and `counsel_status` are not cleared by passing a drill. Only the named legal/compliance and product owners can clear them, and this rubric must not be used as evidence that they were cleared.
