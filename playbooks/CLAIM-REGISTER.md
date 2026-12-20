# Claim Register

This register records the status of legal, product, and outcome claims in the legal and content material in this repo. **It is an internal review aid, not legal approval, and not a compliance determination.** Update it whenever a playbook, a source, or a `review_by` date changes, and record the resulting counsel decision in [../legal/COUNSEL-DECISION-LOG.md](../legal/COUNSEL-DECISION-LOG.md).

## How to read this register

| Column | Rule |
|--------|------|
| **Claim ID** | Stable reference (`CR-###`) quoted from playbooks, decks, and the objection cards. Never reuse an ID for a different claim. |
| **Status** | One of the four values below. No other value is permitted. |
| **Source** | The evidence the claim rests on. A missing source means the status cannot be better than `unverified`. |
| **As-of date** | The date the source was last verified. A stale as-of date makes the claim `unverified` again. |
| **Owner** | The single accountable person for keeping the claim true and re-dating it. |
| **Review by** | The date the claim must be re-verified or removed. Past this date the claim is stale and must not be used. |
| **Legal review needed** | `Yes` means the claim must not be used in any customer-facing material until counsel has signed it off. |
| **Counsel decision ref** | The `CD-###` row in [../legal/COUNSEL-DECISION-LOG.md](../legal/COUNSEL-DECISION-LOG.md) that approved, rejected, or left this claim open. `none — not yet reviewed` means counsel has not looked at it. |

### Permitted status values

| Status | Meaning |
|--------|---------|
| `source-backed` | Verified against the cited source as of the cited date. The wording still has not been approved by counsel unless the counsel decision ref says so. |
| `contested` | Review found the attribution or wording to be inconsistent with the amending act or the consolidated text. The claim has been corrected where the correction is mechanical, the correction is recorded in `legal/ai-act-excerpts.json`, and a `CD-###` row is open. Must not be presented as settled law. |
| `author-reported example` | Reported by the author and labelled as such wherever it appears. Not independently verified. |
| `unverified` | No verified source, or a source whose pinpoint has not been confirmed. Must not be presented as fact. |
| `removed` | Deleted from the material. Do not restore without evidence, a source, and a counsel decision ref. |

## Register

| claim id | claim | status | source | as-of date | owner | review by | legal review needed | counsel decision ref |
|---|---|---|---|---|---|---|---|---|
| CR-001 | EU AI Act phased dates, including the Annex III high-risk timing, are current as stated | source-backed | EUR-Lex 32024R1689 as amended by 32026R1744; `playbooks/eu-ai-act-objection-playbook/README.md` | 2026-09-22 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — confirm applicability to the intended use case | none — not yet reviewed |
| CR-002 | The Art 99 published ceilings are €35M/7% (Art 99(3), Art 5 prohibited practices), €15M/3% (Art 99(4), other obligations), and €7.5M/1% (Art 99(5), misleading information to authorities) | contested | EUR-Lex 32024R1689, Art 99; `playbooks/eu-ai-act-objection-playbook/README.md`; `orchestrator/compliance_checker.py` | 2026-09-27 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — the paragraph-to-tier mapping was transposed in the previous version of this row; corrected here and recorded in `legal/ai-act-excerpts.json`; counsel must confirm it | CD-014 |
| CR-003 | Art 99 ceilings are presented conditionally only: which tier applies, any Art 99(7) adjustment factor, and the Art 99(6) SME/start-up and Art 99(6a) SMC caps are UNVERIFIED and reserved to counsel | contested | EUR-Lex 32024R1689, Art 99(3)–(7); `orchestrator/compliance_checker.py`; `playbooks/eu-ai-act-objection-playbook/README.md` | 2026-09-27 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — the previous version attributed the adjustment factors to 99(6); corrected and the SME and SMC caps need confirming | CD-014 |
| CR-004 | A FRIA (Art 27) is conditional, not a universal duty: it is directed at deployers that are bodies governed by public law or private entities providing public services, and to deployers of high-risk systems within Art 6(2) | source-backed | EUR-Lex 32024R1689, Arts 6(2) and 27; `playbooks/eu-ai-act-objection-playbook/README.md` | 2026-09-22 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — confirm the stated conditions and scope | none — not yet reviewed |
| CR-005 | Art 4 AI literacy applies to providers and deployers from 2025-02-02, and as replaced by Regulation (EU) 2026/1744 it mandates no specific or sufficient level of literacy | contested | EUR-Lex 32024R1689, Art 4; `playbooks/eu-ai-act-objection-playbook/README.md` | 2026-09-27 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — the previous version of this row asked counsel to confirm a "sufficient level" standard that the replacing text does not contain; the claim is corrected and the exact amended wording needs confirming | CD-015 |
| CR-006 | Art 25 role-shift conditions (own name, substantial modification, changing a non-high-risk system's intended purpose into a high-risk one) can move provider obligations to a deployer | source-backed | EUR-Lex 32024R1689, Art 25; `playbooks/eu-ai-act-objection-playbook/README.md` | 2026-09-22 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — confirm the conditions as stated | none — not yet reviewed |
| CR-007 | Art 26 deployer duties: use per instructions of use, staffed human oversight, input-data logs under the deployer's control, worker information, and DPIA where GDPR requires one | source-backed | EUR-Lex 32024R1689, Art 26; GDPR Art 35; `playbooks/eu-ai-act-objection-playbook/README.md` | 2026-09-22 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — confirm the checklist against the article | none — not yet reviewed |
| CR-008 | GPAI: Art 51 classifies models with systemic risk (compute presumption at 51(2)), Art 52 is the procedure, Art 53 carries the provider obligations including 53(1)(c) copyright and the 53(2) open-source carve-out, and Art 55 applies once a model is designated | contested | EUR-Lex 32024R1689, Arts 51–56; `orchestrator/compliance_checker.py`; `legal/ai-act-excerpts.json` | 2026-09-27 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — the previous version mapped obligations to Art 51 and transparency to Art 52 and put the compute threshold in Art 55(1); all three are corrected and need confirming | CD-010, CD-017 |
| CR-009 | The Irish competent-authority roster is a PROVISIONAL list of real Irish public bodies; no entry is verified as an Art 70 designated authority and the roster count is not a legal fact | source-backed | `orchestrator/ireland_ai_act.py`; `orchestrator/compliance_checker.py` | 2026-09-22 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — counsel must confirm the current designation instrument | none — not yet reviewed |
| CR-010 | `orchestrator/compliance_checker.py` output is non-authoritative and carries `legal_notice`, `as_of`, `counsel_status`, `sources`, and `requires_counsel_review`, and never returns a compliance verdict | source-backed | `orchestrator/compliance_checker.py` | 2026-09-22 | Ratin Sharma (repo owner) | 2026-12-22 | No — internal control, but the wording is counsel-facing | none — not yet reviewed |
| CR-011 | The playbook contains 15 objections across 10 categories, with stable IDs 1.1 through 10.1 | source-backed | `playbooks/eu-ai-act-objection-playbook/README.md`; `orchestrator/evals/taxonomy.json` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | No — internal taxonomy, not legal authority | none — not yet reviewed |
| CR-012 | GDPR Art 6(1)(f) is a **proposed** lawful basis for the Ireland B2B prospecting motion | unverified | GDPR Art 6(1)(f); `legal/LIA-TEMPLATE.md`; `playbooks/ireland-ae-outbound-sequence.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — LIA, targeting, and balancing assessment required | none — not yet reviewed |
| CR-013 | The Art 14 notice carries the deploying organisation (controller) — placeholder, a privacy contact, and a DPO status that is not yet approved, and its data-source list matches the Apollo/Hunter/Sales Navigator/LinkedIn/company-site usage described in the playbook | unverified | GDPR Art 14; `playbooks/ireland-ae-outbound-sequence.md`; `templates/legal/PRIVACY-NOTICE-DRAFT.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — approve controller identity, notice wording, source list, and DPO designation | none — not yet reviewed |
| CR-014 | Irish electronic communications require a counsel-approved channel position under S.I. 336/2011 Reg 13; a named work email is not automatically safe and scraped or purchased lists are not soft opt-in | source-backed | S.I. 336/2011 Reg 13; `playbooks/ireland-ae-outbound-sequence.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — approve the specific channel, consent, and suppression design | none — not yet reviewed |
| CR-015 | The Gmail address is a privacy contact only and is not automatically a DPO | source-backed | `playbooks/ireland-ae-outbound-sequence.md`; `playbooks/CLAIM-REGISTER.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — confirm the controller and any appointed DPO | none — not yet reviewed |
| CR-016 | 40% more pipeline | removed | `playbooks/ireland-ae-outbound-sequence.md`; `playbooks/CLAIM-REGISTER.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — do not restore without evidence and approval | CD-001 (do not restore) |
| CR-017 | €380K in qualified pipeline and 90→45-day rep ramp | removed | `playbooks/ireland-ae-outbound-sequence.md`; `playbooks/call-block.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — do not restore as evidence without source material | CD-001 (do not restore) |
| CR-018 | 3x retrofit cost | removed | `playbooks/eu-ai-act-objection-playbook/README.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — replace only with a source-backed, use-case-specific estimate | CD-001 (do not restore) |
| CR-019 | 48-hour technical dossier delivery | removed | `playbooks/eu-ai-act-objection-playbook/README.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — delivery commitments need product and counsel approval | CD-001 (do not restore) |
| CR-020 | Under-two-week deployment, six-to-eight-week review timing, and two-to-three-week review compression | removed | `playbooks/eu-ai-act-objection-playbook/README.md`; `playbooks/call-block.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | No — do not present as benchmarks | CD-001 (do not restore) |
| CR-021 | $1M pipeline in 90 days and six months saved by a 15-minute call | removed | `playbooks/ireland-ae-outbound-sequence.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | No — use only as an explicitly labelled example target if needed | CD-001 (do not restore) |
| CR-022 | The 25-dial connect shape, email acceptance rate, and $100K pipeline target are example targets, not benchmarks | unverified | `playbooks/call-block.md`; `playbooks/ireland-ae-outbound-sequence.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | No — label and measure; do not imply evidence | none — not yet reviewed |
| CR-023 | Product claims about documentation, disclosure controls, training, and review evidence | unverified | `playbooks/eu-ai-act-objection-playbook/README.md`; `playbooks/call-block.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | Yes — verify product capability and approve the representation | none — not yet reviewed |
| CR-024 | Author-reported US$1.5M+ closed across three B2B sales roles, at 120–150% of quota. At Brand Bing: US$300K booked in one year (US$540K annual contract value), 10–12 meetings a month | author-reported example | `playbooks/eu-ai-act-objection-playbook/README.md`; `AUTHOR.md` | 2026-09-24 | Ratin Sharma (repo owner) | 2026-12-22 | No — do not present as independently verified evidence | none — not yet reviewed |
| CR-025 | The pilot privacy notice and pilot terms are drafts and are not approved for pilot data collection or external launch | source-backed | `templates/legal/PRIVACY-NOTICE-DRAFT.md`; `templates/legal/PILOT-TERMS-DRAFT.md` | 2026-09-27 | Ratin Sharma (repo owner) | 2026-12-27 | Yes — counsel must approve before any pilot data is collected | none — not yet reviewed |
| CR-026 | The documents in `legal/` are drafting templates and registers; none records an approved legal conclusion or a counsel sign-off | source-backed | `legal/README.md` | 2026-09-27 | Ratin Sharma (repo owner) | 2026-12-27 | Yes — each template requires qualified counsel review before use | none — not yet reviewed |

## Open blockers that only counsel can close

These are not claim-register rows. They are questions with no source-backed answer in this repo, tracked until counsel answers them in [../legal/COUNSEL-DECISION-LOG.md](../legal/COUNSEL-DECISION-LOG.md).

| # | Question | Where it surfaces | Log ref |
|---|----------|------------------|----------|
| B-1 | Controller legal identity, registered address, and whether a DPO is appointed | `playbooks/ireland-ae-outbound-sequence.md`, `templates/legal/PRIVACY-NOTICE-DRAFT.md` | `CD-002` |
| B-2 | Lawful basis for the Ireland outbound motion, and the completed LIA | `legal/LIA-TEMPLATE.md` | `CD-003` |
| B-3 | Approved cold-outbound channel and consent position under S.I. 336/2011 Reg 13 | `playbooks/ireland-ae-outbound-sequence.md` | `CD-004` |
| B-4 | Which Art 99 tier and adjustment/cap questions apply to this business | `orchestrator/compliance_checker.py` | `CD-005` |
| B-5 | The current Irish Art 70 designation instrument and the real competent-authority roster | `orchestrator/ireland_ai_act.py` | `CD-006` |
| B-6 | Processor / subprocessor list and international transfer mechanism for the pilot | `legal/PROCESSOR-TRANSFER-REGISTER.md` | `CD-007` |
| B-7 | Whether a DPIA is required for the pilot and the objection-copilot use case | `legal/DPIA-ASSESSMENT.md` | `CD-008` |
| B-8 | Whether the pilot itself is an AI system with any AI Act obligations, and in which role | `legal/LIA-TEMPLATE.md`, `orchestrator/compliance_checker.py` | `CD-009` |
