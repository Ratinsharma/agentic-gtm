import asyncio
import csv
from decimal import Decimal
from pathlib import Path

import pytest

from integrations.sequencer import SequencerExporter
from orchestrator.security.csv_safe import sanitize_csv_value
from workflows.crm_sync import SalesforceSync


@pytest.mark.parametrize(
    "value",
    [
        "=1+1",
        " +SUM(A1:A2)",
        "-2+3",
        "@SUM(A1:A2)",
        "\t=1+1",
        "\r=1+1",
        "\n=1+1",
        "\x00=1+1",
    ],
)
def test_formula_like_strings_are_prefixed_once(value):
    assert sanitize_csv_value(value) == f"'{value}"


@pytest.mark.parametrize("value", [0, -10, 1250.5, Decimal("-99.25")])
def test_real_numeric_values_are_preserved(value):
    assert sanitize_csv_value(value) is value


def test_safe_strings_are_preserved():
    assert sanitize_csv_value("Acme Ltd") == "Acme Ltd"
    assert sanitize_csv_value(None) is None


@pytest.mark.parametrize("fmt", ["outreach", "salesloft"])
def test_sequencer_csv_exports_sanitize_every_cell(tmp_path, fmt):
    output_dir = tmp_path / fmt
    exporter = SequencerExporter(output_dir=str(output_dir))
    deal = {
        "id": "deal-1",
        "company": "=HYPERLINK(\"https://example.invalid\")",
        "contact": "\r+Private Contact",
        "title": "\tInternal title",
        "email": "-blocked@example.com",
        "phone": "@123",
    }

    paths = exporter.export([deal], fmt=fmt)
    with open(paths["csv"], newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert rows
    for row in rows:
        for value in row.values():
            assert not value.startswith(("=", "+", "-", "@", "\t", "\r"))


def test_salesforce_csv_export_sanitizes_and_preserves_amount(tmp_path):
    sync = SalesforceSync(export_dir=str(tmp_path))
    path = sync.export_opportunities(
        [
            {
                "external_id": "deal-1",
                "company": "=Unsafe()",
                "contact": " Jane Doe ",
                "email": "+blocked@example.com",
                "notes": "\rInternal objection notes",
                "value": 1234.5,
                "close_date": "2026-12-31",
            }
        ]
    )

    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    row = rows[0]
    assert row["Company"] == "'=Unsafe()"
    assert row["Email"] == "'+blocked@example.com"
    assert row["Description"] == "'\rInternal objection notes"
    assert row["Amount"] == "1234.5"
    assert row["CloseDate"] == "2026-12-31"


def test_hubspot_csv_export_sanitizes_every_cell(tmp_path):
    from workflows.crm_sync import HubSpotSync

    sync = HubSpotSync(export_dir=str(tmp_path))
    path = sync.export_contacts(
        [
            {
                "company": "=Unsafe()",
                "contact": "\tUnsafe Contact",
                "title": "+Internal title",
                "email": "-blocked@example.com",
                "phone": "@123",
            }
        ]
    )

    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    for value in rows[0].values():
        assert not value.startswith(("=", "+", "-", "@", "\t", "\r"))


def test_salesforce_payload_uses_pipeline_value_and_close_date(tmp_path):
    sync = SalesforceSync(export_dir=str(tmp_path))

    canonical = sync._opportunity_payload(
        {"company": "Acme", "stage": "opportunity", "value": 2500, "close_date": "2026-12-31"}
    )
    legacy = sync._opportunity_payload(
        {"company": "Acme", "stage": "opportunity", "amount": 1750}
    )

    assert canonical["Amount"] == 2500
    assert canonical["CloseDate"] == "2026-12-31"
    assert legacy["Amount"] == 1750
    assert len(canonical["CloseDate"]) == 10


def test_salesforce_prefers_external_id_and_warns_on_legacy_company_key(tmp_path, caplog):
    sync = SalesforceSync(export_dir=str(tmp_path))
    seen = []

    async def capture(sobject, external_id_field, external_id, payload):
        seen.append((sobject, external_id_field, external_id, payload))
        return {"success": True}

    sync.upsert_record = capture

    async def run():
        return await sync.push_opportunities(
            [
                {"external_id": "external-1", "company": "External Co", "value": 10},
                {"company": "Legacy Co", "value": 20},
            ]
        )

    results = asyncio.run(run())

    assert [result["success"] for result in results] == [True, True]
    assert seen[0][2] == "external-1"
    assert seen[1][2] == "Legacy Co"
    assert "record_count=1" in caplog.text
    assert "external-1" not in caplog.text
    assert "Legacy Co" not in caplog.text


def test_salesforce_stage_mapping_is_monotonic():
    mapping = SalesforceSync.STAGE_MAPPING
    stage_order = [
        "identified",
        "researched",
        "connected",
        "messaged",
        "replied",
        "call_booked",
        "call_completed",
        "opportunity",
        "proposal",
        "negotiation",
    ]
    target_order = [
        "Open - Not Contacted",
        "Working - Contacted",
        "Qualified",
        "Qualification",
        "Needs Analysis",
        "Proposal/Price Quote",
        "Negotiation/Review",
    ]
    positions = {stage: index for index, stage in enumerate(target_order)}
    positions_for_stages = [positions[mapping[stage]] for stage in stage_order]

    assert positions_for_stages == sorted(positions_for_stages)
    assert mapping["call_booked"] != "Working - Contacted"
    assert mapping["call_completed"] != "Working - Contacted"
    assert mapping["opportunity"] != "Proposal"
    assert mapping["opportunity"] != mapping["proposal"]


def test_deal_stage_automation_keeps_close_date_contract(tmp_path):
    from workflows.deal_stage_automation import DealStageAutomator

    automator = DealStageAutomator(str(tmp_path / "deals"))
    deal = automator.create_deal("Acme", "jane@example.com")
    assert deal["close_date"] is None

    updated = automator.set_close_date(deal["id"], "2026-12-31")
    assert updated is not None
    assert updated["close_date"] == "2026-12-31"
    assert Path(automator._deal_path(deal["id"])).is_file()
