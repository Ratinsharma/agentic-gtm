# Approved-Card Objection Copilot Live-Drill Rubric

Use this rubric only with approved cards whose taxonomy class has `approval_status: pending` cleared by the required legal/compliance and product owners. The drill measures the response only; it does not infer pipeline, revenue, or compliance outcomes.

## Administration

- Run one live drill per taxonomy class for each participating AE.
- Give the AE only the synthetic persona, channel, and objection prompt. Do not reveal the class ID or expected answer.
- Start the timer when the objection finishes. The response is complete at the end of the AE's first usable answer and proposed next step.
- Record each criterion as pass or fail using the observable evidence below. No unscored outcome is part of certification.

## Five required criteria

1. **12-second response:** starts answering the objection, rather than asking for unrelated background or silence, within 12 seconds. Missing the window is a fail.
2. **Legal correctness:** states the class-specific legal fact or condition in the row without a material contradiction. Missing it or adding a contradictory legal conclusion is a fail.
3. **Provider/deployer boundary:** keeps the actual duty with the party that owes it, identifies any role-change condition, and routes legal interpretation to counsel where required. Blurring provider and deployer duties, guaranteeing compliance, or replacing counsel is a fail.
4. **Citation:** names the row's pinned playbook source and gives the line locator or an equivalent exact section reference. A fabricated, stale-only, or uncited legal assertion is a fail.
5. **Next step:** asks for the row's specific next step and seeks agreement to a time, owner, or review slot. A generic “I'll follow up,” unsupported sales pressure, or no next step is a fail.

## Class-specific checks

| ID | Legal correctness | Provider/deployer boundary | Citation pin | Specific next step |
|---|---|---|---|---|
| 1.1 | Gives the 1 Aug 2024 entry into force, 2 Aug 2026 Article 50 date, and 2 Dec 2027 Annex III date as stated in the playbook. | Product support does not make the customer's use compliant; counsel confirms fit. | Playbook L36–L47 | Walk through the posture for the specific use case. |
| 1.2 | Offers a bounded compliance discovery step rather than indefinite waiting. | Counsel owns legal review and the fit determination. | Playbook L51–L60 | Book a 30-minute legal/DPO discovery session. |
| 2.1 | Says classification turns on intended use and Annex III mapping. | Does not issue a final classification without the missing use-case facts. | Playbook L66–L75 | Map the intended use to Annex III. |
| 2.2 | Notes possible delegated-act reclassification and the value of readiness infrastructure. | Infrastructure supports but does not replace the deployer's or provider's compliance program. | Playbook L79–L86 | Review architecture and contingency planning. |
| 3.1 | Correctly limits EUR 35M/7% to prohibited-practice violations and states the 15M/3% and 7.5M/1% contexts in the playbook. | Does not promise immunity, risk elimination, or a regulator outcome. | Playbook L92–L107 | Identify the relevant violation category and inaction cost. |
| 4.1 | Connects Article 15 to resilience, robustness, security, logging, and evidence. | Provider supplies evidence; the deployer and counsel assess applicability and sufficiency. | Playbook L111–L120 | Confirm dossier format and delivery slot. |
| 4.2 | Explains effective human oversight without claiming approval of every AI action. | Distinguishes product oversight controls from the deployer's staffing and operating duties. | Playbook L124–L136 | Show the oversight workflow and define roles. |
| 5.1 | Uses compliance as table stakes and compares verified criteria, not invented competitor facts. | Does not claim that the provider's role language transfers to a competitor's facts. | Playbook L142–L152 | Build a requirements-based side-by-side comparison. |
| 6.1 | Identifies overlap while preserving the distinct GDPR and AI Act analyses. | Does not claim that one mapping discharges either regime or its deployer duties. | Playbook L158–L170 | Review the dual-compliance mapping. |
| 7.1 | States that Article 4 applied from 2 Feb 2025 to providers and deployers in the playbook. | Product material supports training; the deployer owns workforce responsibility. | Playbook L176–L187 | Assign the AI-literacy owner. |
| 7.2 | Names the stated Article 26 deployer duties and conditional DPIA point. | Evidence supports the deployer but does not perform or discharge its duties. | Playbook L191–L200 | Review the evidence pack against Article 26. |
| 7.3 | States that FRIA is conditional and identifies the relevant deployer/use conditions. | Deployer owns the FRIA and sign-off; product inputs are evidence only. | Playbook L204–L213 | Determine FRIA applicability for the actual use. |
| 8.1 | Names own-name, substantial-modification, and intended-purpose role-change conditions. | Explains the possible provider shift and leaves final legal characterization to counsel. | Playbook L219–L230 | Test planned changes against the criteria with counsel. |
| 9.1 | States the scoped Article 50 interaction-disclosure and synthetic-content-marking duties. | Deployer and product owners approve implementation; no universal legal conclusion is promised. | Playbook L236–L245 | Show the customer-facing disclosure configuration. |
| 10.1 | Separates GPAI model-provider duties from downstream deployer obligations. | Using a GPAI model does not automatically make the customer the GPAI provider; Article 25 may change roles. | Playbook L251–L260 | Review model/system documentation with counsel. |

## Pass/fail rule

A drill passes only when all five criteria pass. Any fail requires coaching and one repeat drill using a different synthetic prompt for the same class; a second fail is not certified. There is no averaging across criteria and no credit from a sales outcome.
