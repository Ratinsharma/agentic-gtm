# AE View: Roles, Ramp, Certification

Who this is for: Account Executives running full-cycle deals on the playbooks in this repo. The AE is the primary audience of the [EU AI Act Objection Playbook](../../playbooks/eu-ai-act-objection-playbook/README.md) — it was written by an AE for AEs — and of the closing stages of the [Ireland AE Outbound Sequence](../../playbooks/ireland-ae-outbound-sequence.md).

Read the playbook itself before this file. This is a usage map, not a replacement.

## Which Playbook Sections Matter, and When

### The objection library — by deal stage

The playbook organizes **15 objections across 10 categories** using stable IDs `1.1` through `10.1` (see [The Objection Library](../../playbooks/eu-ai-act-objection-playbook/README.md#the-objection-library)). It does not group them by deal stage — the staging below is our enablement suggestion for when each category is most likely to surface, so you can pre-load the right material.

| Deal stage | Most likely categories | What to prepare |
|-----------|------------------------|-----------------|
| **Early / discovery** | Category 1 (1.1, 1.2), Category 2 (2.1, 2.2) | Objections 1.1, 1.2, 2.1, 2.2 — plus the discovery questions from the MEDDPICC integration table below |
| **Mid / evaluation** | Category 4 (4.1, 4.2), Category 6 (6.1), Category 8 (8.1), Category 10 (10.1) | Objections 4.1, 4.2, 6.1, 8.1, 10.1 — documentation prompts and article mappings |
| **Late / closing** | Category 3 (3.1), Category 5 (5.1), Category 7 (7.1–7.3), Category 9 (9.1) | Objections 3.1, 5.1, 7.1–7.3, 9.1 — cost-of-inaction questions and competitive positioning |

Staging is a guide, not a script: a DPO objection can land on the first call. The playbook's per-objection responses are the source of truth.

### MEDDPICC hooks — where each objection is a qualification moment

Each objection in the playbook carries a MEDDPICC hook. The ones worth memorizing first:

- **Objection 1.1** ("waiting for full enforceability") → **Metrics + Decision Process**: quantify the cost of waiting, identify who pulls the trigger (full response and hook in the [playbook](../../playbooks/eu-ai-act-objection-playbook/README.md#the-objection-library)).
- **Objection 1.2** (legal said hold off) → **Champion + Decision Criteria**: turn legal into an ally with a concrete regulatory mapping to review.
- **Objection 2.1** ("is your system high-risk?") → **Identify Pain + Decision Criteria**: answer with regulatory precision — classification depends on the use case, not the technology.
- **Objection 3.1** (penalties) → **Metrics + Economic Buyer + Pain**: cost of inaction, who owns the risk decision.
- **Objection 7.1** (Article 4 AI literacy) → **Decision Process + Champion**: surface a live obligation with a fixed date and route it to whoever can unblock enablement.

The full element-by-element mapping is in [MEDDPICC + EU AI Act Integration](../../playbooks/eu-ai-act-objection-playbook/README.md#meddpicc--eu-ai-act-integration).

### The Paper Process — use it throughout the cycle, not just at objection time

The playbook's Paper Process section (same integration page) lists five moments: **discovery**, **qualification**, **demo**, **proposal**, **closing**. Discovery and closing get specific lines in the playbook; use them as prompts before improvising your own.

### Phone objections

The five EU AI Act trigger lines prospects actually say on the phone have 12-second spoken lines, long versions, and pushback branches in [The 25-Dial Call Block](../../playbooks/call-block.md#phone-versions-the-5-eu-ai-act-objections), numbered to match the playbook's categories. Use the phone versions on live calls; jump to the full written response for follow-up emails.

### When the objection comes in live — the Objection Copilot

If the pilot app is switched on for you, this is the flow. It exists to save you the
lookup during a live call, not to replace the playbook.

1. **Paste the objection verbatim.** Do not tidy it. The router matches on the words
   the prospect actually used, and rewriting the sentence throws away the signal.
   Fill in market, role and persona if you know them — one keyword hit plus a role
   is the difference between an answer and a question back to you.
2. **Press `Ctrl`+`Enter`.** `/` focuses the box, `o` overrides the category, `c` copies
   the primary artefact, `n` copies the CRM note, `?` lists every shortcut.
3. **If it asks which category, pick.** It will not guess between two close cards; a
   wrong confident answer costs you the call.
4. **Read the source line before you speak.** Every answer carries its pinpoint, as-of
   date, and a plain-English note on how well that pinpoint has been checked. If it
   says the citation was found wrong and corrected but not yet confirmed by a lawyer,
   do not quote the article number at the prospect.
5. **Tick the four pre-send boxes.** They are stored with the run so the pilot review
   can see which step gets skipped.
6. **Copy, don't paraphrase.** The written block is written to be pasted into a
   follow-up email. Rewriting it puts you back to the playbook.

**What it will not do, so you do not wait for it:** it will not handle an objection
outside the fifteen categories (it refuses and shows you the list), it will not write
to your CRM, it will not estimate a penalty or tell you which Art 99 tier applies, and
it will not tell you that a duty applies — that is counsel's call, and every card
carries `counsel_status: pending` until a lawyer signs off.

### Multi-threading and closing

- **Multi-threading:** Week 3 of the [Ireland sequence](../../playbooks/ireland-ae-outbound-sequence.md#week-3-acceleration--conversion) — 3+ stakeholders mapped to MEDDPICC, mutual action plan, and each new stakeholder gets their own Art 14 notice + opt-out on first touch.
- **Closing:** Week 4 of the [Ireland sequence](../../playbooks/ireland-ae-outbound-sequence.md#week-4-closing--expansion) — pipeline push with truthful urgency only (no fake scarcity), pilot offer, retrospective metrics.

## Guardrails (non-negotiable)

- The objection playbook is **sales enablement, not legal advice**. Customer obligations under Arts 4, 25, 26, 27, 50 remain with the deployer; have counsel review any compliance representation you make.
- Never quote a fine tier without context — the €35M/7% tier is for prohibited practices (Article 5), not ordinary high-risk obligations. Getting this wrong on a call costs credibility the playbook took pages to build.
- If a prospect says stop at any point in any channel: acknowledge, stop, log the opt-out within 24 hours. No objection response is worth a suppressed account.
- The [Provider vs Deployer roles table](../../playbooks/eu-ai-act-objection-playbook/README.md#roles-provider-vs-deployer) is the single highest-leverage page in the playbook — get who-owes-what straight on the first call and half the objections dissolve.

## Ramp and Certification

- Competencies by stage: [../ramp/30-60-90.md](../ramp/30-60-90.md)
- Comprehension quiz (AE section): [../certification/quiz.md](../certification/quiz.md)
- Manager sign-off: [../certification/sign-off.md](../certification/sign-off.md)
