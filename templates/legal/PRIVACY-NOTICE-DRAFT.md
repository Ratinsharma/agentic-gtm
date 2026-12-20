Template only. Not in use. This repository operates no service.

# Private Pilot Data Notice - Draft

**Status: draft for qualified EU counsel review. Do not publish or collect pilot personal data using this draft until counsel approves it.**

## Controller

The deploying organisation (controller) — placeholder is the responsible party named in this template. The final legal name, business address, privacy contact, and any designated DPO must be inserted and approved before any use.

## Purpose

The pilot evaluates whether a source-backed objection workflow helps AEs prepare for EU AI Act objections during live opportunities. The pilot does not provide legal advice, determine risk classification, or send customer-facing messages.

## Data processed

The pilot may process:

- pilot email and authentication events;
- objection text entered by the AE;
- limited deal context entered by the AE;
- generated response metadata and feedback;
- technical security and performance events.

Do not enter customer names, email addresses, phone numbers, credentials, special-category data, or confidential customer documents.

## Legal basis, notices, and processors

The final notice must state the legal basis for account administration, objection processing, security, feedback, and any optional analytics. It must identify each processor and subprocessor actually used by the pilot, document international transfers, and describe processor and subprocessor obligations. The processor list is **not final**: no hosting vendor is named. `legal/PROCESSOR-TRANSFER-REGISTER.md` records the hosting vendor and transfer mechanism as unconfirmed and no vendor has been engaged. This draft therefore names no vendor as confirmed, and the names may only be added once the corresponding register row is `confirmed` and `CD-007` is decided.

## Retention and deletion

The technical default is a 30-day pilot retention period for run and feedback records. The final notice must confirm the approved period, deletion process, backup expiry, and how a user can request access, correction, deletion, restriction, or objection.

## Security

The pilot uses invite-only access, signed sessions, CSRF protection, tenant isolation, request-size limits, no public registration, and no automatic outbound actions. Secrets belong only in an operator's secret store, never in this repository.

## User responsibilities

A pilot participant must use synthetic or de-identified objection text, review every response, avoid treating output as legal advice, and escalate material questions to the appropriate counsel or DPO.
