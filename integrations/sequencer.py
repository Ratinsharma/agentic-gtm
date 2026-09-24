"""Sequencer bridge — export deal/lead data to Outreach and Salesloft import formats.

Reads deal JSON files matching the ``workflows/deal_stage_automation.py`` deal
structure (id, company, contact, stage, source, value, probability, created_at,
updated_at, history, next_actions) plus the optional contact fields (title,
email, phone) used by ``workflows/crm_sync.py``, and writes sequencer-shaped
CSV/JSON files ready for import.

CLI:
    python -m integrations.sequencer --format outreach --input "data/deals/*.json"
"""

import argparse
import csv
import glob
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from orchestrator.security.csv_safe import sanitize_csv_row

OUTREACH_COLUMNS = [
    "Sequence Name",
    "Assigned To",
    "Title",
    "Company",
    "Email",
    "Phone",
]

SALESLOFT_COLUMNS = [
    "First Name",
    "Last Name",
    "Email",
    "Title",
    "Company",
    "Phone",
    "Cadence ID",
]

DEFAULT_SEQUENCE_NAME = "Ireland AE Outbound Sequence"
DEFAULT_ASSIGNED_TO = "Ratin"


class SequencerError(Exception):
    """Raised when input deal files are missing or malformed."""


def load_deals(input_glob: str) -> list:
    """Load deal records from a glob of JSON files.

    Accepts a single deal object per file (DealStageAutomator.create_deal shape),
    a list of deal objects, or an object with a ``deals`` list.
    """
    matches = sorted(glob.glob(input_glob))
    files = [m for m in matches if Path(m).is_file()]
    if not files:
        if matches:
            raise SequencerError(
                f"--input {input_glob!r} matched no files (only directories). "
                "Pass a glob of deal JSON files, e.g. --input 'data/deals/*.json'."
            )
        raise SequencerError(
            f"No input files matched --input {input_glob!r}. "
            "Pass a glob of deal JSON files, e.g. --input 'data/deals/*.json'."
        )

    deals = []
    for path in files:
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SequencerError(f"Invalid JSON in {path}: {exc}") from exc
        except OSError as exc:
            raise SequencerError(f"Cannot read {path}: {exc}") from exc
        deals.extend(_extract_deals(payload, path))
    return deals


def _extract_deals(payload: object, source_path: str) -> list:
    if isinstance(payload, dict):
        candidates = payload["deals"] if isinstance(payload.get("deals"), list) else [payload]
    elif isinstance(payload, list):
        candidates = payload
    else:
        raise SequencerError(
            f"{source_path} is not a deal JSON file (expected a deal object, "
            "a list of deals, or an object with a 'deals' list)."
        )

    deals = []
    for index, item in enumerate(candidates):
        if not isinstance(item, dict):
            raise SequencerError(f"{source_path}[{index}] is not a deal object.")
        if not any(item.get(key) for key in ("company", "contact", "email")):
            raise SequencerError(
                f"{source_path}[{index}] does not look like a deal from "
                "workflows/deal_stage_automation.py (missing company/contact/email)."
            )
        deals.append(item)
    return deals


def map_deal(deal: dict, sequence_name: str, assigned_to: str, cadence_id: str = "") -> dict:
    """Map a deal dict to sequencer-shaped fields."""
    name_parts = str(deal.get("contact") or "").split()
    return {
        "id": deal.get("id") or "",
        "company": deal.get("company") or "",
        "contact": deal.get("contact") or "",
        "title": deal.get("title") or "",
        "email": deal.get("email") or "",
        "phone": deal.get("phone") or "",
        "stage": deal.get("stage") or "identified",
        "value": deal.get("value", 0),
        "source": deal.get("source") or "",
        "first_name": name_parts[0] if name_parts else "",
        "last_name": " ".join(name_parts[1:]) if len(name_parts) > 1 else "",
        "sequence_name": sequence_name,
        "assigned_to": assigned_to,
        "cadence_id": cadence_id,
    }


class SequencerExporter:
    """Export deals to Outreach/Salesloft import files (CSV + JSON)."""

    FORMATS = ("outreach", "salesloft")

    def __init__(
        self,
        output_dir: str = "data/sequencer",
        sequence_name: str = DEFAULT_SEQUENCE_NAME,
        assigned_to: str = DEFAULT_ASSIGNED_TO,
        cadence_id: str = "",
    ):
        self.output_dir = Path(output_dir)
        self.sequence_name = sequence_name
        self.assigned_to = assigned_to
        self.cadence_id = cadence_id

    def export(self, deals: list, fmt: str = "outreach") -> dict:
        """Write the import CSV and JSON manifest for the requested format."""
        if fmt not in self.FORMATS:
            raise SequencerError(
                f"Unknown format {fmt!r}. Supported formats: {', '.join(self.FORMATS)}."
            )

        mapped = [map_deal(d, self.sequence_name, self.assigned_to, self.cadence_id) for d in deals]
        self.output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        paths = {}
        if fmt == "outreach":
            paths["csv"] = self._write_outreach_csv(mapped, f"outreach_import_{timestamp}.csv")
        else:
            paths["csv"] = self._write_salesloft_csv(mapped, f"salesloft_people_{timestamp}.csv")
        paths["json"] = self._write_json_manifest(mapped, fmt, timestamp)
        return paths

    def _write_outreach_csv(self, mapped: list, filename: str) -> str:
        output_path = self.output_dir / filename
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=OUTREACH_COLUMNS)
            writer.writeheader()
            for row in mapped:
                writer.writerow(sanitize_csv_row({
                    "Sequence Name": row["sequence_name"],
                    "Assigned To": row["assigned_to"],
                    "Title": row["title"],
                    "Company": row["company"],
                    "Email": row["email"],
                    "Phone": row["phone"],
                }))
        return str(output_path)

    def _write_salesloft_csv(self, mapped: list, filename: str) -> str:
        output_path = self.output_dir / filename
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=SALESLOFT_COLUMNS)
            writer.writeheader()
            for row in mapped:
                writer.writerow(sanitize_csv_row({
                    "First Name": row["first_name"],
                    "Last Name": row["last_name"],
                    "Email": row["email"],
                    "Title": row["title"],
                    "Company": row["company"],
                    "Phone": row["phone"],
                    "Cadence ID": row["cadence_id"],
                }))
        return str(output_path)

    def _write_json_manifest(self, mapped: list, fmt: str, timestamp: str) -> str:
        manifest = {
            "format": fmt,
            "generated_at": datetime.now().isoformat(),
            "sequence_name": self.sequence_name,
            "assigned_to": self.assigned_to,
            "cadence_id": self.cadence_id or None,
            "deal_count": len(mapped),
            "records": mapped,
        }
        output_path = self.output_dir / f"sequencer_export_{fmt}_{timestamp}.json"
        output_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return str(output_path)


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m integrations.sequencer",
        description="Export deal JSONs to Outreach/Salesloft import files (CSV + JSON).",
    )
    parser.add_argument(
        "--format",
        choices=list(SequencerExporter.FORMATS),
        default="outreach",
        help="Target sequencer format (default: outreach).",
    )
    parser.add_argument(
        "--input",
        help="Glob of deal JSON files, e.g. 'data/deals/*.json'.",
    )
    parser.add_argument(
        "--output-dir",
        default="data/sequencer",
        help="Directory for generated import files (default: data/sequencer).",
    )
    parser.add_argument(
        "--sequence-name",
        default=DEFAULT_SEQUENCE_NAME,
        help="Outreach 'Sequence Name' column value.",
    )
    parser.add_argument(
        "--assigned-to",
        default=DEFAULT_ASSIGNED_TO,
        help="Outreach 'Assigned To' column value.",
    )
    parser.add_argument(
        "--cadence-id",
        default="",
        help="Salesloft 'Cadence ID' column value (leave blank to fill in Salesloft).",
    )
    args = parser.parse_args(argv)

    if not args.input:
        print(
            "Error: --input is required. Pass a glob of deal JSON files, "
            "e.g. --input 'data/deals/*.json'.",
            file=sys.stderr,
        )
        return 1

    try:
        deals = load_deals(args.input)
        exporter = SequencerExporter(
            output_dir=args.output_dir,
            sequence_name=args.sequence_name,
            assigned_to=args.assigned_to,
            cadence_id=args.cadence_id,
        )
        paths = exporter.export(deals, fmt=args.format)
    except SequencerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Exported {len(deals)} deal(s) to {args.format} format:")
    for kind, path in paths.items():
        print(f"  {kind}: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
