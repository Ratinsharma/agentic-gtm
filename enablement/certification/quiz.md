# Role Certification Quizzes

Five questions per role (AE / SDR / CSM), with an answer key. Pass mark: 4/5 per role. Answers must be in your own words — copying the playbook line back proves reading, not comprehension.

Sources: the [EU AI Act Objection Playbook](../../playbooks/eu-ai-act-objection-playbook/README.md), the [Ireland AE Outbound Sequence](../../playbooks/ireland-ae-outbound-sequence.md), and [The 25-Dial Call Block](../../playbooks/call-block.md). Re-run the quiz for your role after any playbook update that changes dates, article mappings, or compliance rules.

---

## AE Quiz

1. A prospect says the penalties are up to €35M or 7% of global turnover. What do you say to put that number in context, and why does the distinction matter?
2. "How do we know your AI system isn't high-risk?" — what determines the classification, and what is the single highest-leverage page in the playbook for who-owes-what questions?
3. Objection 1.1 ("we're waiting for the Act to be fully enforceable") is a MEDDPICC moment. Which elements, and what are you doing with each?
4. As of the playbook's current as-of date, which EU AI Act obligations are already binding and which are still ahead? (Name at least three dates.)
5. Your prospect's legal team warns that reconfiguring the system makes them the "provider." What is your two-part answer?

### AE Answer Key

1. The €35M/7% tier is specifically for prohibited practices under Article 5 (social scoring, real-time biometric surveillance). High-risk obligations cap at €15M/3%; incorrect information to authorities at €7.5M/1%. The distinction matters because most buyers are not in the top tier — quoting the top tier without context destroys credibility. (Source: [Objection 3.1](../../playbooks/eu-ai-act-objection-playbook/README.md#the-objection-library))
2. Classification depends on the **use case, not the technology** (support automation likely sits outside Annex III; CV screening or credit scoring is explicitly high-risk). The highest-leverage page is the [Provider vs Deployer roles table](../../playbooks/eu-ai-act-objection-playbook/README.md#roles-provider-vs-deployer) — get who-owes-what straight on the first call and half the objections dissolve. (Sources: Objection 2.1; Roles section)
3. **Metrics** (quantify the cost of waiting) + **Decision Process** (identify who actually pulls the trigger). (Source: [Objection 1.1 MEDDPICC hook](../../playbooks/eu-ai-act-objection-playbook/README.md#the-objection-library))
4. In force since August 2024; prohibitions enforceable since February 2025; GPAI obligations since August 2025; Article 50 transparency binding since 2 August 2026; Annex III high-risk lands 2 December 2027 (moved by the Digital Omnibus). Any three with correct status. (Source: [Objection 1.1](../../playbooks/eu-ai-act-objection-playbook/README.md#the-objection-library))
5. Yes, it's real under Article 25 (own name on the system, substantial modification, or repurposing to high-risk). Two protections: (a) configuration vs. modification — routine admin configuration doesn't cross the substantial-modification line; (b) change documentation shows what you changed vs. what we shipped. (Source: [Objection 8.1](../../playbooks/eu-ai-act-objection-playbook/README.md#the-objection-library))

---

## SDR Quiz

1. A champion replies "no thanks" on LinkedIn. What must happen, by when, and at what level (channel/person/account)?
2. What is the lawful basis for this outbound sequence, and what must exist before launch?
3. Name at least three things every first-touch email/LinkedIn message must make available under the Art 14 privacy notice.
4. In the 25-dial call block: what is the log cap per dial, the maximum voicemails per contact per 30-day cycle, and what happens if the prospect says "not interested" mid-call?
5. The gatekeeper says "we don't take cold calls." Is that the prospect's opt-out? What do you do?

### SDR Answer Key

1. Add to the suppression list **within 24 hours**; suppress at the **person level across all channels** (email + LinkedIn), not just the channel used to opt out — one person's opt-out never suppresses the whole account. (Source: [Suppression List (mandatory)](../../playbooks/ireland-ae-outbound-sequence.md#suppression-list-mandatory))
2. **GDPR Art 6(1)(f) legitimate interests** (B2B prospecting of relevant sales leaders) with an **Art 14 notice on first contact**. A documented LIA must exist before launch and is re-run if targeting changes. (Source: [Lawful Basis & Privacy](../../playbooks/ireland-ae-outbound-sequence.md#lawful-basis--privacy))
3. Any three of: source of data (LinkedIn/company site), purposes (B2B outreach under legitimate interests), 6-month retention period, data-subject rights (access/rectification/erasure/restriction/objection/DPC complaint), DPO contact. (Source: [Art 14 GDPR Privacy Notice](../../playbooks/ireland-ae-outbound-sequence.md#lawful-basis--privacy))
4. **30-second log cap** per dial (outcome code + touch count); **max 2 voicemails** per contact in a 30-day cycle; on "not interested": acknowledge, stop the track, log the verbal opt-out within 24 hours — no category response is worth a suppressed account. (Sources: [Call Block — dial rules and VM rules](../../playbooks/call-block.md#am-power-hour-25-dials))
5. No — it is **routing information**, not the prospect's opt-out. Log it, switch to the email/LinkedIn channel from Week 1, and only suppress the person who actually opts out. Also: never claim to know the person and never dodge "what's this about." (Source: [Gatekeeper Script rules](../../playbooks/call-block.md#gatekeeper-script))

---

## CSM Quiz

1. The repo has no post-sale playbooks. Name two CSM-relevant gaps you must work around, and where the gap list lives.
2. Article 50 transparency has been binding since 2 August 2026. What in-life health-check questions does a CSM ask a deployed customer, and which objection's material do they draw from?
3. Article 4 AI literacy is the clearest expansion hook. Why, and what is the honest limit of that angle?
4. Which section of the Ireland AE Outbound Sequence provides a retrospective structure a CSM can borrow for QBRs, and what is missing from it for a real QBR?
5. A customer asks, after going live, who owes what under the AI Act. What is their role, and what is the one article they need to watch that can flip it?

### CSM Answer Key

1. Any two of: no onboarding/implementation playbook, no QBR template, no churn-risk model, no renewal-stage MEDDPICC, no expansion discovery deck. Gap list: [CSM view — Explicit Gaps](../roles/csm.md). (Source: [roles/csm.md](../roles/csm.md))
2. Questions: is the disclosure configuration live, is there a visible path to a human, is synthetic content marked at generation? Drawn from [Objection 9.1](../../playbooks/eu-ai-act-objection-playbook/README.md#the-objection-library) (transparency in production).
3. Because the obligation has been live since 2 February 2025 for providers *and* deployers, and the playbook states support includes role-based training material L&D teams can drop into existing programs — a real upsell angle. Honest limit: the training material is referenced, not built out in the repo; it is an angle, not a packaged product. (Sources: [Objection 7.1](../../playbooks/eu-ai-act-objection-playbook/README.md#the-objection-library); [roles/csm.md](../roles/csm.md))
4. The [Day 29–30 retrospective](../../playbooks/ireland-ae-outbound-sequence.md#week-4-closing--expansion) — metrics tracked, what worked, what didn't, next-cycle plan. Missing for a real QBR: the metrics are outbound-specific; customer-success metrics must be built separately. (Source: [roles/csm.md](../roles/csm.md))
5. They are the **deployer** (using the system under their own authority), owing Arts 4, 26, 27 duties — and they must watch **Article 25**, which can flip them into the provider role if they substantially modify or white-label the system. (Source: [Roles: Provider vs Deployer](../../playbooks/eu-ai-act-objection-playbook/README.md#roles-provider-vs-deployer))

---

## Scoring

- Pass: 4/5 per role. Manager records the result in the [sign-off checklist](sign-off.md).
- Fail: re-read the cited section, wait at least a day, re-attempt once. Two consecutive fails triggers a manager review of the ramp plan rather than a third re-attempt.
- All quiz answers inherit the playbooks' scope: sales enablement, not legal advice.
