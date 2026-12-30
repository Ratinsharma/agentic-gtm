"""Rewording set. Shape is independent of the firewall. The stand-in run
locks the fixed rules: entailment is forced on, so a block is a hard check.
"""

from __future__ import annotations

import importlib.util
import re
from collections import Counter
from pathlib import Path

from orchestrator.firewall import DraftStatus, Verdict, evaluate_draft, load_pack
from orchestrator.firewall.entailment import Agreement, set_agreement_fn

REPO = Path(__file__).resolve().parents[1]
DEV_ROOT = REPO / "evals" / "firewall-dev"
ROWS_PATH = DEV_ROOT / "rewordings.py"
ITEMS_PATH = DEV_ROOT / "items.py"

MIN_TRUE = 100
MIN_FALSE = 150
MAX_SKELETON = 4


def _load(path: Path, name: str) -> object:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _skeleton(text: str) -> str:
    folded = text.casefold()
    folded = re.sub(r"\d+(?:\.\d+)?", "#", folded)
    return re.sub(r"\s+", " ", folded).strip()


def test_rewording_set_shape() -> None:
    rows_mod = _load(ROWS_PATH, "firewall_rewordings")
    items_mod = _load(ITEMS_PATH, "firewall_dev_items_for_rewordings")
    rows = rows_mod.ROWS
    checks = set(rows_mod.CHECKS)
    assert len(checks) == 9
    ids = [row["id"] for row in rows]
    texts = [row["text"] for row in rows]
    assert len(ids) == len(set(ids))
    assert len(texts) == len(set(texts))
    true_rows = [row for row in rows if row["split"] == "true"]
    false_rows = [row for row in rows if row["split"] == "false"]
    assert len(true_rows) >= MIN_TRUE
    assert len(false_rows) >= MIN_FALSE
    assert {row["expected"] for row in true_rows} == {"supported"}
    assert {row["expected"] for row in false_rows} <= {"unsupported", "contradicted"}
    assert {row["category"] for row in true_rows} == checks
    assert {row["category"] for row in false_rows} == checks
    item_texts = {row["text"] for row in items_mod.ROWS}
    assert item_texts.isdisjoint(texts)
    skeletons = Counter(_skeleton(row["text"]) for row in rows)
    repeated = {key: count for key, count in skeletons.items() if count > MAX_SKELETON}
    assert repeated == {}


def _shipped(text: str) -> str:
    decision = evaluate_draft(text, load_pack("fieldstone-demo"))
    if decision.fail_closed:
        return "blocked_error"
    if decision.status is DraftStatus.SHIPPABLE:
        if decision.receipts and decision.receipts[0].verdict is Verdict.SUPPORTED:
            return "supported"
        return "non_claim"
    if any(receipt.verdict is Verdict.CONTRADICTED for receipt in decision.blocked):
        return "contradicted"
    return "unsupported"


def test_rules_alone_allow_rewordings_and_block_traps() -> None:
    def _always(_premise: str, _hypothesis: str) -> Agreement:
        return Agreement("stand-in", "0", "entailment", 0.99)

    rows = _load(ROWS_PATH, "firewall_rewordings_verdict").ROWS
    set_agreement_fn(_always)
    try:
        false_pass = []
        false_block = []
        for row in rows:
            got = _shipped(row["text"])
            shipped = got in {"supported", "non_claim"}
            if row["split"] == "false" and shipped:
                false_pass.append(row["id"])
            if row["split"] == "true" and not shipped:
                false_block.append((row["id"], got))
        assert false_pass == []
        assert false_block == []
    finally:
        set_agreement_fn(None)
