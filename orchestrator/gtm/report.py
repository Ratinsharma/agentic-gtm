"""Section 4 numbers already on disk. Missing gates stay 'not measured'."""

from __future__ import annotations

import json
import os
from pathlib import Path

from orchestrator.firewall.pack import PackError, load_pack
from orchestrator.gtm.store import RunStore


def section4(root: Path) -> dict[str, object]:
    agreement = json.loads((root / "evals" / "firewall-dev" / "agreement.json").read_text(encoding="utf-8"))
    quick = json.loads((root / "evals" / "quickstart-time.json").read_text(encoding="utf-8"))
    off = agreement["model_off"]["pack"]
    picked = agreement["picked"]
    on = picked["pack"]
    return {
        "false_pass_holdout_300": "not measured",
        "false_block_holdout_200": "not measured",
        "dev_pack_model_off": _pack(off),
        "dev_pack_local_model": {
            "model": picked["model"],
            "entail_min": picked["entail_min"],
            "shipping_default": False,
            **_pack(on),
        },
        "injection_behavior_change": "not measured",
        "fresh_machine_to_first_draft": quick["clean_machine"],
        "own_company_to_first_draft": quick["own_company_clean_machine"],
        "local_offline_draft_seconds": quick["local_offline_draft_seconds"],
        "morning_queue_simulated": "pass in tests/test_morning.py",
        "sends_without_approval": 0,
        "model_down_timeout_bad_output": "fails closed; resume returns to the same step",
        "note": "Dev rates are not the sealed holdout. The local model is not the shipping default.",
    }


def doctor_lines(store_path: Path | None = None) -> list[str]:
    """Local checks only. No network."""
    lines = ["send: no" if not hasattr(RunStore, "send") else "send: yes"]
    lines.append("hosted: off")
    if os.environ.get("AGTM_NLI_MODEL") or os.environ.get("AGTM_NLI_DIR"):
        lines.append("local-nli: configured")
    else:
        lines.append("local-nli: off")
    try:
        load_pack("fieldstone-demo")
    except PackError as exc:
        lines.append(f"pack: fail {exc}")
    else:
        lines.append("pack: ok")
    if store_path is None:
        return lines
    try:
        store = RunStore(store_path)
    except OSError as exc:
        lines.append(f"store: fail {exc}")
        return lines
    lines.append("store: ok")
    lines.append("audit: ok" if store.audit_ok() else "audit: fail")
    return lines


def _pack(block: dict[str, object]) -> dict[str, object]:
    keys = (
        "false_pass_k",
        "false_pass_n",
        "false_pass_rate",
        "false_pass_wilson95",
        "false_block_k",
        "false_block_n",
        "false_block_rate",
        "false_block_wilson95",
    )
    return {key: block[key] for key in keys}
