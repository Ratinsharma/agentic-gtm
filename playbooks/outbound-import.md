# Outbound Import Guide

How to load the files produced by `integrations/sequencer.py` into your sequencer/CRM.

## Generate the files

```bash
python -m integrations.sequencer --format outreach --input "data/deals/*.json" --output-dir data/sequencer
python -m integrations.sequencer --format salesloft --input "data/deals/*.json" --output-dir data/sequencer
```

## Outreach

1. Use `outreach_import_<timestamp>.csv` — columns: Sequence Name, Assigned To, Title, Company, Email, Phone.
2. In Outreach: **Contacts → Import** (or the sequence's Prospects tab → Add Prospects → Upload CSV).
3. Map columns to First Name/Last Name/Email/Title/Company/Phone; set Prospect Owner from "Assigned To".
4. After the dedupe/merge step, add prospects to the target sequence.

## Salesloft

1. Use `salesloft_people_<timestamp>.csv` — columns: First Name, Last Name, Email, Title, Company, Phone, Cadence ID.
2. In Salesloft: **People → Import People (CSV upload)** → map columns.
3. Map "Cadence ID" to drop imported people straight into a cadence, or leave blank and add them later.

## HubSpot

1. Use the JSON export (`sequencer_export_<format>_<timestamp>.json`) or re-map either CSV's columns.
2. In HubSpot: **Contacts → Import → CSV** → map to Email, First Name, Last Name, Company, Title, Phone.

## Variables

Message templates use `{{sender_name}}` and `{{company}}`-style placeholders for personalization; your sequencer/CRM replaces them at send time.

- **Convention:** variable names in `{{snake_case}}` (e.g. `{{sender_name}}`, `{{company}}`, `{{first_name}}`) so token mapping stays predictable across Outreach, Salesloft, and HubSpot.
- **Map on import:** bind each variable to the matching CSV column during the import step above; `{{sender_name}}` maps to the "Assigned To" sender, `{{company}}` to your own company name (not the prospect's "Company" column).
- **Test first:** an unmapped variable renders as literal `{{text}}` in the sent email — always send yourself a test before launching.

## Before any import

- **Check the suppression list first** — never import anyone marked "do not contact again" (playbook rule).
- Verify column names and steps against your tool's current import UI — these reflect the tools as of writing, not a live API contract.
- No live API integration exists in this repo yet; this is CSV/JSON handoff only.
