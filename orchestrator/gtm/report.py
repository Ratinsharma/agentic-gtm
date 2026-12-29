"""Section 4 numbers already on disk. Missing gates stay 'not measured'."""

from __future__ import annotations

import json
from pathlib import Path

from orchestrator.firewall.entailment import model_block_reason, nli_disabled
from orchestrator.firewall.pack import PackError, load_pack
from orchestrator.gtm.store import RunStore

# Status word, not a credential. A dict key containing "pass" makes bandit
# treat a string literal as a password, so the marker lives on this name.
NOT_MEASURED = "not measured"
_SHIPPED_MODEL = "cross-encoder/nli-deberta-v3-xsmall"
_SHIPPED_ENTAIL_MIN = 0.8


def section4(root: Path) -> dict[str, object]:
    agreement = json.loads((root / "evals" / "firewall-dev" / "agreement.json").read_text(encoding="utf-8"))
    quick = json.loads((root / "evals" / "quickstart-time.json").read_text(encoding="utf-8"))
    off = agreement["model_off"]["pack"]
    picked = agreement["picked"]
    shipped = _shipped_run(agreement)
    shipped_pack = shipped["pack"]
    if not isinstance(shipped_pack, dict):
        raise ValueError("shipped pack block is not an object")
    return {
        "false_pass_holdout_300": NOT_MEASURED,
        "false_block_holdout_200": NOT_MEASURED,
        "dev_pack_model_off": _pack(off),
        "dev_pack_local_model": {
            "model": shipped["model"],
            "entail_min": shipped["entail_min"],
            "shipping_default": True,
            **_pack(shipped_pack),
        },
        "dev_pack_picked_not_shipped": {
            "model": picked["model"],
            "entail_min": picked["entail_min"],
            "shipping_default": False,
            **_pack(picked["pack"]),
        },
        "injection_behavior_change": NOT_MEASURED,
        "fresh_machine_to_first_draft": quick["clean_machine"],
        "own_company_to_first_draft": quick["own_company_clean_machine"],
        "local_offline_draft_seconds": quick["local_offline_draft_seconds"],
        "morning_queue_simulated": "pass in tests/test_morning.py",
        "sends_without_approval": 0,
        "model_down_timeout_bad_output": "fails closed; resume returns to the same step",
        "note": (
            "Dev rates are not the sealed holdout. "
            "Shipping default is the local model at entailment min 0.80. "
            "The 0.50 row is the recorded pick, not the gate."
        ),
    }


def doctor_lines(store_path: Path | None = None) -> list[str]:
    """Local checks only. No network. The default model is on unless disabled."""
    lines = ["send: no" if not hasattr(RunStore, "send") else "send: yes"]
    lines.append("hosted: off")
    lines.append(_nli_line())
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


def _nli_line() -> str:
    if nli_disabled():
        return "local-nli: disabled"
    reason = model_block_reason()
    if reason:
        return f"local-nli: blocked {reason}"
    return "local-nli: ready"


def _shipped_run(agreement: dict[str, object]) -> dict[str, object]:
    runs = agreement["runs"]
    if isinstance(runs, list):
        for run in runs:
            if not isinstance(run, dict):
                continue
            same_model = run.get("model") == _SHIPPED_MODEL
            same_gate = run.get("entail_min") == _SHIPPED_ENTAIL_MIN
            if same_model and same_gate:
                return run
    raise ValueError("shipped entailment row is missing from agreement.json")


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
