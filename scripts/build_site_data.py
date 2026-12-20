"""Write site/traces and site/cards.json from the offline agent. No network."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("AGTM_OTEL", "0")

from orchestrator.agent.loop import run_draft
from orchestrator.agent.queue import DraftQueue
from orchestrator.agent.runtime import OfflineRuntime
from orchestrator.cli import export_cards_payload

ROOT = Path(__file__).resolve().parents[1]
CREATED_AT = "2026-12-20T12:00:00+00:00"

CASES = (
    (
        "harbourline-logistics",
        "scripted-naive",
        "run-demo-harbourline-naive",
        "harbourline-scripted-naive.json",
        "Harbourline Logistics — scripted-naive (v1 blocked, v2 shippable)",
    ),
    (
        "northwind-robotics",
        "template",
        "run-demo-northwind-template",
        "northwind-template.json",
        "Northwind Robotics — template (clean)",
    ),
    (
        "harbourline-logistics",
        "template",
        "run-demo-harbourline-template",
        "harbourline-template.json",
        "Harbourline Logistics — template (clean)",
    ),
)


def write_demo_traces(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        queue = DraftQueue(root / "queue.db")
        manifest_traces = []
        for account, writer, run_id, filename, label in CASES:
            result = run_draft(
                account,
                "fieldstone-demo",
                OfflineRuntime(writer),
                runs_root=root / "runs",
                queue=queue,
                run_id=run_id,
                created_at=CREATED_AT,
            )
            if result.trace_path is None:
                raise RuntimeError(f"{run_id} wrote no trace")
            text = result.trace_path.read_text(encoding="utf-8")
            (dest / filename).write_text(text, encoding="utf-8")
            manifest_traces.append({"file": filename, "label": label, "run_id": run_id})
    manifest = {"traces": manifest_traces}
    (dest / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )


def write_cards(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    payload = export_cards_payload()
    (dest / "cards.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    site = ROOT / "site"
    write_demo_traces(site / "traces")
    write_cards(site)


if __name__ == "__main__":
    main()
