---
owner: Ratin Sharma (repo owner)
version: "1.1"
review_by: 2026-12-22
status: Draft — NOT approved for live outreach
counsel_status: pending
---

# 🇮🇪 Ireland AE Outbound Sequence

*Structure follows [playbooks/_TEMPLATE.md](_TEMPLATE.md). Review cadence: quarterly — last reviewed 2026-09-22, next review by 2026-12-22. Front-matter `status` is **Draft — NOT approved for live outreach** and `counsel_status` is `pending`; the word "Active" must not be used for this playbook until a counsel decision is recorded in [../legal/COUNSEL-DECISION-LOG.md](../legal/COUNSEL-DECISION-LOG.md).*

## 30-Day Multi-Channel Outreach Playbook for Ireland AI Market

---

## Lawful Basis & Privacy

All outbound in this sequence is subject to EU/Irish privacy and electronic-communications rules. This playbook is not a legal approval.

> **NOT YET APPROVED FOR LIVE OUTREACH:** The controller identity, privacy notice, DPO designation, and electronic-communications channel rules below are assumptions and placeholders. Do not send until counsel has approved the controller, notice, channel, lawful basis, opt-out process, retention period, and suppression-list process. Track that approval as `CD-002`, `CD-003`, and `CD-004` in [../legal/COUNSEL-DECISION-LOG.md](../legal/COUNSEL-DECISION-LOG.md).

### Draft GDPR position: Legitimate Interests — Art 6(1)(f) GDPR

- **Purpose:** B2B prospecting of relevant sales leaders at AI/SaaS companies for a directly relevant offering. This is a proposed purpose, not an approved lawful-basis determination.
- **Necessity:** The controller must document why the selected channel is necessary and proportionate, including the data sources, audience, and alternatives considered.
- **Balancing:** The controller must document the expected impact on the recipient and safeguards. Re-run the LIA before launch and whenever targeting, channels, or data sources change.
- **Where the assessment lives:** [../legal/LIA-TEMPLATE.md](../legal/LIA-TEMPLATE.md) is the blank assessment to complete. It is a DRAFT and contains no approved conclusion.

### Art 14 GDPR Privacy Notice (first contact)

Every approved first-touch message must make the approved notice available (link to a full notice or include a short form):

1. **Source of data:** the notice must name **every** source actually used, and the record must match the tooling in [Tools & Resources](#tools--resources) below — LinkedIn (public profile and/or LinkedIn Sales Navigator search results), Apollo.io, Hunter.io, and the company website. The controller must decide, with counsel, which of these are in scope for the notice and must not describe a source as "public" merely because a tool returned it. Record the actual source for each contact; a per-contact source field is required before the first send.
2. **Purposes:** B2B outreach about sales/AI workflow services under the controller's approved lawful basis. This is a proposed purpose until counsel approves it.
3. **Retention period:** Prospect records kept **6 months** from last contact, then deleted (suppression-list entries kept only to honor the opt-out). This period is a proposed operating assumption and requires counsel approval.
4. **Data-subject rights:** Right of access, rectification, erasure, restriction, objection, and complaint to the Data Protection Commission (Ireland's supervisory authority).
5. **Controller legal name:** `[the deploying organisation (controller) — placeholder; LEGAL NAME; NOT YET APPROVED]`.
6. **Controller identity / address:** `[the deploying organisation (controller) — placeholder; IDENTITY AND ADDRESS; NOT YET APPROVED]`.
7. **Privacy contact:** `ratinsharma99@gmail.com` — privacy contact only; a Gmail address is not automatically a DPO designation.
8. **DPO:** `[the deploying organisation (controller) — placeholder; APPOINTED DPO; NOT YET APPROVED]`. Do not describe the privacy contact as a DPO unless that appointment is confirmed in writing.

**Short-form notice consistency rule:** the short form, the full notice at [PRIVACY-NOTICE-DRAFT.md](../templates/legal/PRIVACY-NOTICE-DRAFT.md), and the per-contact source record must say the same thing about sources. If the tooling changes, all three change together or none of them change.

**Where the notice can fit, and where it cannot.** A 300-character LinkedIn connection request cannot carry the Art 14 information, so it does not pretend to. It points to the approved notice instead:

- **Email first touch (notice fits):** *"You're receiving this because I found your professional contact information in [approved source] and believe it is relevant to your role. Here's our privacy notice: [approved link]. Not interested? One click and I won't contact you again: [unsubscribe]."*
- **LinkedIn connection request (notice does not fit — offer it, do not compress it):** send the approved notice as the first message after acceptance, and say so in the request. A consent-request or personal-data summary that is truncated to fit 300 characters is not a compliant substitute for the notice; counsel decides whether the offer-and-send pattern is sufficient for a LinkedIn first touch, and the request must not imply that the notice has already been provided when it has not.

### Irish electronic communications — S.I. 336/2011 Reg 13

Regulation 13 of S.I. No. 336/2011 is the citation used for this gate.

- A named work email, a corporate address, or a public profile is **not automatically safe for cold email**. Scraped or purchased lists are not soft opt-in and must not be treated as consent.
- Any prior-consent or other consent-based channel must be approved by counsel before use. Record the consent, its scope, the permitted purpose, the opt-out route, and the suppression handling.
- Until counsel approves the channel and basis, do not use cold email. Use only the approved channel and the approved notice; do not rely on this playbook as a determination that a particular send is lawful.
- Every approved email carries a **one-click "do not contact again"** link — honor it immediately.

### CAN-SPAM (if US contacts are included)

- Include a **valid physical postal address** identifying the sender.
- Provide a **working unsubscribe/opt-out** mechanism and honor it within 10 business days (this playbook targets **24 hours**).
- No misleading headers or subject lines.

### Suppression List (mandatory)

- **Check the suppression list before every send** — skip anyone marked "do not contact again."
- **Add all unsubscribes/opt-out replies to the suppression list within 24 hours** of receipt (email, LinkedIn, or verbal).
- Suppress at the person level across all channels (email + LinkedIn), not just the channel used to opt out.
- Referral asks, social tagging, and multi-threaded stakeholders are all sends — the same check applies.

---

## Week 1: Foundation & Research

**Day 0 prerequisite:** create your suppression list (Notion DB or CRM field: `do_not_contact = true`, with channel + date) before sending anything. Every email, LinkedIn, and referral template in this playbook carries a one-click / "do not contact again" opt-out — never send a version without it.

### Day 1-2: Account Mapping
**Target:** 50 AI/SaaS companies with Ireland presence

**Account Tiers:**
- **Tier 1 (10 accounts):** Irish scale-ups with inside-sales teams hiring in Ireland (e.g., [Irish fintech Series B], [Dublin B2B SaaS scale-up], [Enterprise Ireland client scaling sales])
- **Tier 2 (20 accounts):** EU companies hiring AI roles with an Ireland presence (e.g., [EU bank with Dublin ops hub], [EU telco Dublin office], [EU retailer EMEA support centre])
- **Tier 3 (20 accounts):** Other relevant EU buyers actively hiring sales/AI roles (e.g., [EU mid-market SaaS hiring AEs], [EI-backed deep-tech spinout], [EU logistics firm adopting AI tooling]). Skip hyperscalers and frontier labs (e.g., Microsoft, Google, AWS, Anthropic, OpenAI) — they are not realistic cold-email buyers for this offering.

**Research Actions:**
1. Identify VP Sales, Head of Sales, Sales Director at each account
2. Find LinkedIn profile + email (use Apollo.io, Hunter.io, LinkedIn Sales Navigator, or manual search — every one of these is a data source that the Art 14 notice must account for, see item 1 under [Art 14 GDPR Privacy Notice](#art-14-gdpr-privacy-notice-first-contact))
3. Map to MEDDPICC: identify current pain points from job postings, press releases, earnings calls
4. Score account fit (1-5) based on: AI maturity, sales team size, current tooling, funding stage
5. **Record the actual data source per contact** — one of LinkedIn profile, LinkedIn Sales Navigator result, Apollo.io, Hunter.io, or company website — in a per-contact field, and check the suppression list before adding anyone. Never sequence anyone already suppressed. If a contact has more than one source, record all of them.

### Day 3-4: Message Development

**Core Value Prop:** "I help AI sales teams in EMEA build agentic workflows that automate MEDDPICC qualification and objection handling."

**Message Templates:**

> **Mandatory:** every email and LinkedIn template below ends with a one-click / "do not contact again" opt-out. Never send a version without it. Check the suppression list first.

**Template variables:** `{{sender_name}}` = your name, `{{company}}` = your company — fill both at send time. The worked examples below keep names concrete so you can see the finished shape.

**LinkedIn Connection Request (300 chars):**

> Hi [Name], I help AI sales leaders in EMEA build agentic workflows that automate MEDDPICC qual and objection handling. Saw [company] is [specific trigger] — would love to connect and share what's working. If you'd rather not hear from me, reply "no thanks" and I won't contact you again.

> **The Art 14 notice does not fit in 300 characters — do not compress it to fit.** Send the approved notice as the first message after acceptance, and tell the prospect it is coming. Do not write "see our privacy notice" and then send nothing. If counsel approves a different LinkedIn first-touch pattern, record it in [../legal/COUNSEL-DECISION-LOG.md](../legal/COUNSEL-DECISION-LOG.md) as `CD-002` before use.

**Cold Email (150 words):**
> Subject: [Company] + agentic sales workflows
>
> Hi [Name],
>
> I noticed [company] is [specific trigger — hiring AEs, expanding EMEA, new product launch]. Congrats.
>
> I help AI sales teams in EMEA build agentic workflows that automate MEDDPICC qualification and objection handling. I can share an author-reported example only where the underlying evidence is available; it is not a guarantee of results.
>
> Worth a 15-min call this week?
>
> You're receiving this because I found your professional contact information in [approved source] and believe it's relevant to your role. Full privacy notice: [approved link]. Not interested? One click and I won't contact you again: [one-click unsubscribe]
>
> Best,
> {{sender_name}}

**Follow-up Email (75 words):**
> Subject: Re: [Company] + agentic sales workflows
>
> Hi [Name],
>
> Following up on my note about [company]'s [specific trigger — e.g. recent EMEA hiring push]: I put together an author-reported example of agentic MEDDPICC workflows. I can share the source material where available; it is not evidence of typical results.
>
> Here's the 2-min Loom: [link]
>
> Worth 15 minutes this week? If now's not the right time, reply "not now" and I'll follow up [specific month].
>
> Not interested at all? One click and I won't contact you again: [one-click unsubscribe]
>
> Best,
> {{sender_name}}

**US Contacts (if any): CAN-SPAM footer must appear in every email:**
> {{sender_name}} / {{company}}, [full physical postal address]. To stop receiving these emails, click here: [unsubscribe]. Unsubscribes are processed within 24 hours.

### Worked Examples (research filled in)

The templates above with real-style research dropped in, so you can see the finished shape before writing your own. Named-example accounts use the placeholder-brand format — swap in real names at send time.

**Worked Example — Cold Email**

Target account: [example: Irish fintech scaling to Series B]. Trigger: a Dublin AE hiring push ahead of the raise.

> Subject: [example: Irish fintech scaling to Series B] + agentic sales workflows
>
> Hi [example: Aoife — VP Sales],
>
> I noticed [example: Irish fintech scaling to Series B] is hiring 12 AEs in Dublin ahead of a Series B raise — congrats. A hiring push can make qualification consistency harder to maintain; that is a hypothesis to validate.
>
> I help AI sales teams in EMEA build agentic workflows that automate MEDDPICC qualification and objection handling. I can share an author-reported example only where the underlying evidence is available; it is not evidence of typical results.
>
> Worth a 15-min call this week?
>
> You're receiving this because I found your professional contact information in [approved source] and believe it's relevant to your role. Full privacy notice: [approved link]. Not interested? One click and I won't contact you again: [one-click unsubscribe]
>
> Best,
> Ratin

**Worked Example — LinkedIn Connection Request**

Same account and trigger as the worked email, so the two touches tell one coherent story.

> Hi [example: Aoife — VP Sales], I help AI sales leaders in EMEA build agentic workflows that automate MEDDPICC qual and objection handling. Saw [example: Irish fintech scaling to Series B] is hiring 12 AEs in Dublin — would love to connect and share what's working. If you'd rather not hear from me, reply "no thanks" and I won't contact you again.

*Note: the bracketed placeholder-brand is longer than the template's `[company]`, which pushes the worked example past the 300-char ceiling. With a real company name in place, it lands back under the limit — check the final char count before sending. The Art 14 notice still does not fit at 300 characters; the first message after acceptance carries it, as described above.*

### Day 5-7: Outreach Execution

**Daily Targets:**
- 10 LinkedIn connection requests
- 5 cold emails
- 3 follow-ups to previous week
- 2 personalized video messages (Loom) — each ends with the opt-out line noted below

**Video/Loom messages (Day 5-7):** end with a spoken or captioned opt-out line — "If you'd rather not hear from me, reply 'no thanks' and I won't contact you again."

**Channel Mix:**
- LinkedIn: 50% of outreach
- Email: 30% of outreach
- Video: 10% of outreach
- Warm intros: 10% of outreach

**Pre-Send Compliance Check (every send, every channel):**
1. Verify recipient is **not on the suppression list** — skip if present
2. Confirm the Art 14 privacy notice is linked/available on first contact (email: included or linked in the message; LinkedIn: sent as the first message after acceptance)
3. Confirm the one-click / "do not contact again" opt-out line is present
4. Log any opt-out reply to the suppression list **within 24 hours** (email, LinkedIn, or verbal)
5. Confirm the recorded data source for this contact matches what the notice says was used

---

## Week 2: Deepening & Social Proof

### Day 8-10: Content Amplification
**LinkedIn Posts (daily):**
1. "I analyzed 50 AI sales job postings in Ireland. Here's what they all want:" (data-driven)
2. "The #1 mistake AI sales teams make in EMEA:" (objection handling)
3. "How I'd map a $1M pipeline example selling AI in Ireland" (example target, not a measured result)

**Engagement Actions:**
- Comment on 10 target accounts' posts daily
- Share 3 relevant articles with commentary
- Tag 2 connections per post — but only after checking the suppression list; never tag anyone who has opted out

### Day 11-14: Referral Engine Activation
**Apex Referral System:**
1. Identify 20 "champions" — people who responded positively
2. Ask each for 2 introductions to sales leaders
3. Offer value first: share a playbook, make an introduction, give feedback
4. **Track manually:** log each referral in a CRM "Referred By" field or a tracking spreadsheet (columns: referrer, contact referred, date, status). No automation script exists for this yet — use the spreadsheet until CRM fields are set up.
5. Before asking a champion for intros, check the suppression list — skip anyone who has opted out

**Referral Ask Template:**
> "Hey [Name], glad you found [content] valuable. I'm looking to connect with more sales leaders in the AI space in Ireland. Anyone in your network you'd recommend I reach out to? Happy to return the favor however I can. If you'd rather I not message you again, just say the word and I won't."

**Referral outreach is also outbound** — check the suppression list before every ask; if a champion has opted out, skip them entirely.

---

## Week 3: Acceleration & Conversion

### Day 15-17: Multi-Threading
**Multi-threading compliance note:** before touching additional stakeholders at an account, check the suppression list and give each new contact their own Art 14 first-contact notice + opt-out. One person's opt-out suppresses only that person, not the whole account.

**For each active opportunity:**
- Identify 3+ stakeholders (economic buyer, champion, user, technical)
- Map each to MEDDPICC
- Tailor message to each persona
- Create mutual action plan
- Each new stakeholder gets the same Art 14 notice + opt-out on first touch

### Day 18-21: Objection Handling

**Objection response for "no thanks / not interested":** "Understood — I've noted that and won't contact you again. If anything changes, my door's open." Add them to the suppression list within 24 hours.

**Top 5 Objections + Responses:**

1. **"We're not looking right now"**
   > "Totally understand. A short discovery call can help clarify the current process and the next useful step. Worth a quick chat? If you'd rather I not follow up at all, just say so and I won't contact you again."

2. **"Send me more info"**
   > "Happy to. What specifically are you most interested in? I have case studies on [X], [Y], [Z]. I'll send the most relevant one. And if you'd rather not hear from me again after that, one reply of 'no thanks' and I'll stop."

3. **"We already have a solution"**
   > "That's great. Most companies I talk to have something in place. The question is: is it giving you the results you need? If yes, awesome — and I'll leave you to it (just say the word and I won't reach out again). If not, I'd love to show you what's possible."

4. **"No budget"**
   > "I get it. Budgets are tight. The question is: what's the cost of NOT solving this? If I can show you a path to [specific ROI], would that change the conversation? If not, no hard feelings — reply 'stop' and I won't contact you again."

5. **"Talk to my boss"**
   > "Absolutely. I'd love to. What would they need to see to say yes? Let me prepare that for you. (Note: if you'd rather I not contact you directly anymore, say so and I'll only go through the path you prefer.)"

---

## Week 4: Closing & Expansion

### Day 22-25: Pipeline Push

**Actions:**
- Follow up with all open opportunities
- Send personalized case studies
- Offer pilot program (2-week free trial)
- Truthful urgency CTA (no fake scarcity): "If mapping Q[quarter] pipeline is a priority, I can hold 15 minutes this week — book here: [link]"
- Check suppression list before every send; add any opt-out replies within 24 hours

### Day 26-28: Social Proof Amplification
- Request testimonials from happy connections (skip anyone on the suppression list)
- Share wins publicly (with permission)
- Tag connections in success stories — check the suppression list first; never tag or name anyone who has opted out

### Day 29-30: Retrospective & Plan

**Measurement — every metric with definition, baseline, example target, and capture method (one canonical table; targets set before the cycle, never back-filled). The targets below are examples to tune, not evidence or benchmarks:**

| Metric | Definition | Baseline | Example target | Capture |
|--------|------------|----------|--------|---------|
| Connection requests sent | LinkedIn connection requests dispatched in the 30-day cycle | 0 at day 0 (or prior-cycle actual) | 100 | CRM field `connection_requests_sent` or manual outreach log |
| Connection acceptance rate | Accepted requests ÷ requests sent | 0% (new list) | 20% | Same log, rolled up weekly |
| Emails sent | Cold + follow-up emails delivered | 0 at day 0 | 150 | Sequencer report or manual send log |
| Email open rate | Opens ÷ delivered (tracking-pixel dependent — directional only) | n/a (new cycle) | 40% | Sequencer report |
| Replies received | Any human reply across channels (opt-outs logged separately) | 0 at day 0 | 20 | CRM activity log |
| Calls booked | Meetings scheduled from outbound | 0 at day 0 | 10 | CRM field `call_booked` / Calendly |
| Opportunities created | Qualified opportunities with an agreed next step | 0 at day 0 | 5 | CRM opportunity stage |
| Pipeline generated | Sum of opportunity values created (currency as recorded) | $0 | $100K | CRM opportunity value field |
| Referrals received | Introductions made by champions | 0 at day 0 | 5 | Manual referral log (columns in Day 11-14) |
| Suppression-list checks before sends | Sends preceded by a suppression-list check ÷ total sends | 0 / 0 | 100% | Manual log / CRM check |
| Opt-outs added within 24h | Opt-outs logged within 24 hours ÷ total opt-outs received | 0 / 0 | 100% | Suppression list timestamps |

**Next Month Planning:**
- Double down on what worked
- Kill what didn't
- Expand to new accounts
- Refine messaging
- Re-review the LIA and suppression list before the next cycle

---

## Call Block

The 25-dial calling structure is now written — see [call-block.md](call-block.md) for the full playbook.

- **AM power hour:** 25 dials in a fixed morning block — 08:30–09:45 local, five sets of 5, 30-second log per dial (full structure in [call-block.md](call-block.md)).
- **Opener:** one-line permission-based opener referencing a trigger — full script and branches in [call-block.md](call-block.md).
- **Voicemail variants (3):** value, proof, and multi-thread — all drafted in [call-block.md](call-block.md). All call scripts and voicemails carry the same do-not-contact-again handling as the email/LinkedIn templates: check the suppression list before every dial, and log verbal opt-outs within 24 hours.
- **EU AI Act objections on the phone:** the 5 objection lines from the [EU AI Act Objection Playbook](eu-ai-act-objection-playbook/README.md) have 12-second spoken lines, long versions, and pushback branches in [call-block.md](call-block.md), numbered to match that playbook's categories.

---

## Tools & Resources

**Suppression list:** one shared list (Notion DB or CRM view: `do_not_contact = true`, plus channel and date) of every address/profile marked "do not contact again." Check it before every send; add new opt-outs within 24 hours.

| Tool | Purpose | Cost |
|------|---------|------|
| Apollo.io | Contact database | $49/mo |
| Hunter.io | Email verification | $49/mo |
| Loom | Video messages | Free |
| Calendly | Meeting scheduling | Free |
| Notion | Suppression list + manual tracking (pipeline/referral logging is manual; sequencer/CRM integration is on the roadmap — see `workflows/crm_sync.py`) | Free |
| LinkedIn Sales Navigator | Advanced search | $79/mo |

**Data-source note:** Apollo.io, Hunter.io, and LinkedIn Sales Navigator are contact-data tools, and every record they return is a data source for the Art 14 notice. Adding or removing a tool from this table is a change to the notice — update the notice, the per-contact source field, and the LIA together, or do not change the tool. Whether using any of these tools is consistent with the approved lawful basis and the S.I. 336/2011 channel position above is a question for counsel (`CD-003`, `CD-004`), not a decision this playbook makes.

---

## Success Metrics (30-Day Example Targets)

These are example targets to tune for the pilot, not measured results or benchmarks. Definitions, baselines, and capture methods for every line below: see the Measurement table in [Day 29-30: Retrospective & Plan](#day-29-30-retrospective--plan).

| Metric | Target |
|--------|--------|
| New connections | 100 |
| Conversations started | 20 |
| Calls booked | 10 |
| Opportunities created | 5 |
| Pipeline generated | $100K |
| Referrals received | 5 |
| Unsubscribes honored within 24h | 100% |
| Sends preceded by suppression-list check | 100% |

---

*Part of the agentic-gtm toolkit. See `orchestrator/` for automation scripts.*

*Privacy: a GDPR Art 6(1)(f) legitimate-interests position and an Art 14 notice are **proposed for this motion and are not approved** — see [../legal/LIA-TEMPLATE.md](../legal/LIA-TEMPLATE.md) and [../legal/COUNSEL-DECISION-LOG.md](../legal/COUNSEL-DECISION-LOG.md). Contact / privacy requests: ratinsharma99@gmail.com (privacy contact only; not a DPO unless appointed in writing). Do-not-contact-again requests are honored within 24 hours.*
