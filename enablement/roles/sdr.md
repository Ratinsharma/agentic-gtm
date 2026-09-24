# SDR View: Roles, Ramp, Certification

Who this is for: Sales Development Representatives running outbound prospecting from this repo. The SDR's home files are the [Ireland AE Outbound Sequence](../../playbooks/ireland-ae-outbound-sequence.md) (the full 30-day motion), [The 25-Dial Call Block](../../playbooks/call-block.md) (the calling structure), and the [Outbound Import Guide](../../playbooks/outbound-import.md) (getting lists into your sequencer/CRM).

The sequence was written as a full-cycle AE sequence; SDRs own Weeks 1–3 of it and hand qualified meetings to AEs. The compliance rules apply to every step regardless of who runs it.

## Outbound Sequence — What SDRs Own

### Day 0 prerequisite (before any send)

- Create the suppression list (Notion DB or CRM field: `do_not_contact = true`, with channel + date) — [Suppression List rules](../../playbooks/ireland-ae-outbound-sequence.md#suppression-list-mandatory).
- Every template in the sequence carries a one-click / "do not contact again" opt-out. Never send a version without it.

### Week 1: foundation, research, first touches

- **Account mapping (Day 1–2):** 50 AI/SaaS companies with Ireland presence across three tiers — [Day 1-2: Account Mapping](../../playbooks/ireland-ae-outbound-sequence.md#day-1-2-account-mapping). Skip hyperscalers and frontier labs; they are not realistic cold-email buyers for this offering.
- **Message development (Day 3–4):** LinkedIn connection request (300 chars), cold email (150 words), follow-up (75 words) — templates and worked examples in the [sequence](../../playbooks/ireland-ae-outbound-sequence.md#week-1-foundation--research).
- **Execution (Day 5–7):** daily targets of 10 connection requests, 5 cold emails, 3 follow-ups, 2 video messages; channel mix is LinkedIn 50% / email 30% / video 10% / warm intros 10%.
- **Pre-send compliance check on every send, every channel:** suppression list check, Art 14 notice available on first contact, opt-out line present, opt-out replies logged within 24 hours.

### Weeks 2–3: deepen, refer, multi-thread

- **Content amplification (Day 8–10)** and the **referral engine (Day 11–14)** — tagging and referral asks are sends too; the same suppression check applies.
- **Multi-threading (Day 15–17):** each new stakeholder gets their own Art 14 first-contact notice + opt-out; one person's opt-out suppresses only that person, not the account.
- **Objection handling (Day 18–21):** the generic top-5 responses live in [Week 3 of the sequence](../../playbooks/ireland-ae-outbound-sequence.md#week-3-acceleration-conversion). For EU AI Act–specific objections, route to the [objection playbook](../../playbooks/eu-ai-act-objection-playbook/README.md#the-objection-library) and hand the deal thread to the AE — SDRs should know the five phone trigger lines but are not expected to run full compliance discovery.

## Call Block — the 25-dial structure

Full playbook: [The 25-Dial Call Block](../../playbooks/call-block.md). The SDR-relevant parts:

- **AM power hour:** 08:30–09:45 local, Tuesday–Thursday preferred; Tier 1 accounts first; phone-only block; 30-second log cap per dial — [AM Power Hour](../../playbooks/call-block.md#am-power-hour-25-dials).
- **Opener:** permission-based ("can I take 30 seconds…") with branches for "not a good time," "what's this about," and "not interested" — [The 15-Second Opener](../../playbooks/call-block.md#the-15-second-opener-permission-based).
- **Gatekeeper:** never claim to know the person, never dodge "what's this about," log the gatekeeper's name and best time — [Gatekeeper Script](../../playbooks/call-block.md#gatekeeper-script). A "we don't take cold calls" is routing information, not the prospect's opt-out.
- **Voicemails:** 3 variants (value, proof, multi-thread), ≤25 seconds, max 2 VMs per contact in a 30-day cycle — [Voicemail Variants](../../playbooks/call-block.md#voicemail-variants-3).
- **CRM logging cadence:** outcome codes (`C`/`VM`/`NA`/`GK`/`BAD`), touch counts, objection capture verbatim, next step on every connect — [CRM Logging Cadence](../../playbooks/call-block.md#crm-logging-cadence).

## GDPR Rules — the part you cannot skip

All of this is in [Lawful Basis & Privacy](../../playbooks/ireland-ae-outbound-sequence.md#lawful-basis--privacy) at the top of the sequence. Read it before Day 1.

| Rule | What it means for you |
|------|----------------------|
| **Art 6(1)(f) legitimate interests** | B2B prospecting of relevant sales leaders is the lawful basis — a documented LIA must exist before launch, and it is re-run if targeting changes. You only use professional contact details; no special-category data. |
| **Art 14 privacy notice** | Every approved first-touch email/LinkedIn message makes the notice available: data source (LinkedIn/company site), purposes, 6-month retention, data-subject rights, controller identity, privacy contact, and DPO designation if appointed. The suggested first-touch line is in the sequence. |
| **Irish S.I. 336/2011 Reg 13 channel gate** | A named work email is not automatically safe for cold email. Scraped lists are not soft opt-in. Prior-consent or other consent-based channels require counsel approval before use; when in doubt, do not send cold email. |
| **CAN-SPAM (US contacts)** | Valid physical postal address, working unsubscribe honored within 10 business days (this playbook targets 24 hours), no misleading headers. |
| **Suppression list** | Check before every send, add opt-outs within 24 hours, suppress at person level across all channels. Referral asks and tags are sends — same check. |

Verbal opt-outs on calls follow the same rules — log within 24 hours, person-level.

## Account Research — the daily craft

Research actions from [Day 1-2: Account Mapping](../../playbooks/ireland-ae-outbound-sequence.md#day-1-2-account-mapping):

1. Identify VP Sales / Head of Sales / Sales Director at each account.
2. Find LinkedIn profile + email (Apollo.io, Hunter.io, or manual search).
3. Map current pain points to MEDDPICC from job postings, press releases, earnings calls. The stable playbook taxonomy is 15 objections across 10 categories.
4. Score account fit (1–5): AI maturity, sales team size, current tooling, funding stage.
5. **Record the data source per contact** (LinkedIn or company-site URL) for the Art 14 notice, and check the suppression list before adding anyone.

## Tools and CRM Import

- Tool table with costs (Apollo, Hunter, Loom, Calendly, Notion, Sales Navigator) is at the bottom of the [sequence](../../playbooks/ireland-ae-outbound-sequence.md#tools--resources).
- Importing lists into Outreach / Salesloft / HubSpot: [Outbound Import Guide](../../playbooks/outbound-import.md). Honest limits: **CSV/JSON handoff only** — no live API integration exists in this repo yet, and the import steps reflect the tools as of writing, not a live API contract.
- Suppression list is one shared list across all tools; check it before any import too.
- [../sequences/ireland-ae-30day.yaml](../../sequences/ireland-ae-30day.yaml) is the machine-readable step list if your tooling consumes YAML.

## Ramp and Certification

- Competencies by stage: [../ramp/30-60-90.md](../ramp/30-60-90.md)
- Comprehension quiz (SDR section): [../certification/quiz.md](../certification/quiz.md)
- Manager sign-off: [../certification/sign-off.md](../certification/sign-off.md)
