# Processor, Subprocessor and Transfer Register — DRAFT

> **DRAFT — requires qualified counsel. This is not legal advice. This register is deliberately empty of confirmed vendors.** A vendor name here is a *claim to be verified*, never evidence that a processing agreement exists or that a transfer is covered by a lawful mechanism. No row may be marked "confirmed" without a reviewed contract. The outcome belongs in [COUNSEL-DECISION-LOG.md](COUNSEL-DECISION-LOG.md) as `CD-007`.

**What is genuinely known today.** The repo names a hosting platform and a model provider family in prose, and a set of sales tools in a tools table. It contains **no** executed processing agreement, **no** subprocessor list, and **no** transfer mechanism. Every cell below marked `[UNVERIFIED]` is a real gap, not a formatting placeholder.

## 1. Document control

| Field | Value |
|-------|-------|
| Status | DRAFT — no vendor confirmed |
| Controller | `[PLACEHOLDER — CD-002]` |
| Owner | Ratin Sharma (repo owner) |
| Counsel reviewer | `[PLACEHOLDER — no lawyer engaged yet]` |
| Created | 2026-09-27 |
| Review by | 2026-12-27 |
| Re-run triggers | any new vendor, any vendor change of subprocessor list, any change of hosting region, any model-provider change, annually at minimum |

## 2. Processors and subprocessors

Fill `Contract reference` from the actual executed agreement. If there is no agreement, write `NONE — blocker`, do not write a vendor name in that column.

| # | Vendor / service | Role (controller–processor relationship) | Personal data involved | Data subjects | Hosting region | Subprocessors | Transfer mechanism | Contract reference | Status |
|---|-----------------|----------------------------------------|-----------------------|---------------|----------------|---------------|--------------------|--------------------|--------|
| P-01 | `[UNVERIFIED — hosting platform named in the pilot notice]` | `[COMPLETE]` | `[COMPLETE]` | Pilot participants | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |
| P-02 | `[UNVERIFIED — model provider used by the pilot]` | `[COMPLETE]` | `[COMPLETE — is prompt or objection text sent to the provider?]` | Pilot participants | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |
| P-03 | `[UNVERIFIED — transactional email provider]` | `[COMPLETE]` | `[COMPLETE]` | Pilot participants; outbound prospects | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |
| P-04 | `[UNVERIFIED — scheduling / calendar provider]` | `[COMPLETE]` | `[COMPLETE]` | | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |
| P-05 | `[UNVERIFIED — observability / error tracking]` | `[COMPLETE]` | `[COMPLETE — does it capture request bodies, or only metadata?]` | | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |
| P-06 | Apollo.io | `[COMPLETE — prospective contact data provider]` | Business contact details of prospects | Outbound prospects | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |
| P-07 | Hunter.io | `[COMPLETE — email verification]` | Business email addresses | Outbound prospects | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |
| P-08 | LinkedIn / LinkedIn Sales Navigator | `[COMPLETE — platform, and separately a controller in its own right]` | Professional profile data | Outbound prospects | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |
| P-09 | `[UNVERIFIED — sequencer or CRM named as the import target]` | `[COMPLETE]` | | | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |
| P-10 | Notion (suppression list and manual tracking) | `[COMPLETE]` | | | `[UNVERIFIED]` | `[UNVERIFIED]` | `[UNVERIFIED]` | `NONE — blocker` | open |

**Do not delete a row because a tool is dropped from the playbook.** A suppression-list record must remain suppressible for as long as an opt-out must be honoured; dropping the tool does not delete the suppression obligation.

## 3. International transfers

| # | Transfer | From → To | Data | Legal mechanism relied on | Safeguard / supplementary measures | Assessment | Status |
|---|----------|-----------|------|---------------------------|-----------------------------------|------------|--------|
| T-01 | `[UNVERIFIED]` | | | `[UNVERIFIED — the repo asserts no mechanism anywhere]` | `[UNVERIFIED]` | `[PLACEHOLDER — counsel]` | open |
| T-02 | `[UNVERIFIED]` | | | `[UNVERIFIED]` | `[UNVERIFIED]` | `[PLACEHOLDER — counsel]` | open |

**Rules.**

1. A transfer is not compliant because a vendor offers an adequacy decision or standard contractual clauses. Whether the mechanism applies, whether it is executed, and whether a transfer impact assessment is required are counsel questions.
2. Access by a support engineer in another country can be a transfer. Record it.
3. If the answer is "we do not know where the data is stored", that is a blocker to be closed, not a footnote.

## 4. Vendor-change control

| Step | Owner | Rule |
|------|-------|------|
| Any new tool added to `playbooks/ireland-ae-outbound-sequence.md` tools table | Playbook owner | Add a row here **and** update the Art 14 data-source list **and** re-run the LIA (`CD-003`) before use. The three must change together. |
| Any new service touching pilot data | Repo owner | Add a row here, update [ART-30-RECORD.md](ART-30-RECORD.md), and re-open `CD-007`. |
| Any vendor subprocessor-list change | `[PLACEHOLDER]` | Record the change and the date; do not silently inherit it. |
| Any model-provider or model change | Repo owner | Re-open `CD-009` and `CD-010`. |

## 5. Completion checklist

- [ ] Every processor has a signed processing agreement with a reference in this register
- [ ] Every subprocessor is identified, with a change-notification mechanism
- [ ] Every hosting region is confirmed from configuration, not from a marketing page
- [ ] Every third-country transfer has a named, executed mechanism
- [ ] A qualified lawyer has reviewed the register and the decision is logged (`CD-007`)
- [ ] `templates/legal/PRIVACY-NOTICE-DRAFT.md` names the same processors, and the pilot terms name the same approved subprocessors
