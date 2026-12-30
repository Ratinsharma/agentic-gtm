"""Which hard check blocks a true row when entailment always says yes.

Rules alone: ``set_agreement_fn`` returns entailment. The model is not loaded.
``--off`` is ``AGTM_NLI_DISABLE=1``. ``--on`` loads the local model from disk
and does not download. Writes one JSON file. Does not edit the dev rows.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import orchestrator.firewall.verify as verify_mod  # noqa: E402
from orchestrator.firewall import DraftStatus, Verdict, evaluate_draft, load_pack  # noqa: E402
from orchestrator.firewall.entailment import Agreement, set_agreement_fn  # noqa: E402
from orchestrator.firewall.extract import extract_draft  # noqa: E402
from orchestrator.firewall.types import SentenceKind  # noqa: E402
from orchestrator.firewall.verify import (  # noqa: E402
    _absolutes_ok,
    _anchor_ok,
    _conditions_ok,
    _direction_ok,
    _distinctive,
    _entity_ok,
    _modifiers_ok,
    _negated,
    _numbers_ok,
    _scales_ok,
    _word_amounts_ok,
)

ITEMS = ROOT / "evals" / "firewall-dev" / "items.py"
PACK = "fieldstone-demo"


def _rows(path: Path) -> list[dict[str, str]]:
    spec = importlib.util.spec_from_file_location("firewall_probe_rows", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {ITEMS}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = module.ROWS
    if not isinstance(rows, list):
        raise RuntimeError("ROWS must be a list")
    return rows


def _always(_premise: str, _hypothesis: str) -> Agreement:
    return Agreement("stand-in", "0", "entailment", 0.99)


def _failing(sentence_text: str, claim_text: str, claim: object, index: dict, product: str) -> list[str]:
    sentences = extract_draft(sentence_text, tuple(dict.fromkeys(pack.lexicon())))
    claims = [item for item in sentences if item.kind is SentenceKind.CLAIM]
    if not claims:
        return ["not_a_claim"]
    sentence = claims[0]
    failed: list[str] = []
    if not _entity_ok(sentence.text, claim, index):
        failed.append("entity")
    if not _direction_ok(sentence.text, claim_text):
        failed.append("direction")
    if _negated(sentence.text) != _negated(claim_text):
        failed.append("negation")
    if not _absolutes_ok(sentence, claim_text):
        failed.append("absolutes")
    if not _numbers_ok(sentence, claim):
        failed.append("numbers")
    if not _word_amounts_ok(sentence.text, claim_text, claim):
        failed.append("word_amounts")
    if not _modifiers_ok(sentence.text, claim_text):
        failed.append("modifiers")
    if not _scales_ok(sentence.text, claim_text):
        failed.append("scales")
    if not _anchor_ok(sentence.text, claim_text, product):
        failed.append("anchor")
    if not _conditions_ok(sentence.text, claim_text, product):
        failed.append("conditions")
    return failed


def _outcome(text: str) -> tuple[str, str]:
    decision = evaluate_draft(text, pack)
    if decision.fail_closed:
        reason = decision.blocked[0].reason if decision.blocked else "fail_closed"
        return "blocked_error", reason
    if decision.status is DraftStatus.SHIPPABLE:
        if decision.receipts and decision.receipts[0].verdict is Verdict.SUPPORTED:
            return "supported", decision.receipts[0].reason
        return "non_claim", ""
    if any(receipt.verdict is Verdict.CONTRADICTED for receipt in decision.blocked):
        return "contradicted", decision.blocked[0].reason
    reason = decision.blocked[0].reason if decision.blocked else ""
    return "unsupported", reason


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("stand-in", "off", "on"), required=True)
    parser.add_argument("--rows", type=Path, default=ITEMS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print("verify", verify_mod.__file__, flush=True)
    if args.mode == "stand-in":
        os.environ.pop("AGTM_NLI_DISABLE", None)
        set_agreement_fn(_always)
    elif args.mode == "off":
        set_agreement_fn(None)
        os.environ["AGTM_NLI_DISABLE"] = "1"
    else:
        set_agreement_fn(None)
        os.environ.pop("AGTM_NLI_DISABLE", None)

    rows = _rows(args.rows)
    by_id = {claim.id: claim for claim in pack.claims}
    index = _distinctive(pack)
    false_pass: list[str] = []
    false_block: list[dict[str, object]] = []
    true_n = 0
    false_n = 0
    for row in rows:
        got, reason = _outcome(row["text"])
        if row["split"] == "false":
            false_n += 1
            if got == "supported":
                false_pass.append(row["id"])
            continue
        true_n += 1
        if got == "supported":
            continue
        claim = by_id[row["source_claim"]]
        failed = _failing(row["text"], claim.text, claim, index, pack.product)
        false_block.append(
            {
                "id": row["id"],
                "source_claim": row["source_claim"],
                "outcome": got,
                "reason": reason,
                "checks": failed,
            }
        )
    first = Counter(item["checks"][0] if item["checks"] else "none" for item in false_block)
    payload = {
        "mode": args.mode,
        "true_n": true_n,
        "false_n": false_n,
        "false_pass_k": len(false_pass),
        "false_block_k": len(false_block),
        "false_pass_ids": false_pass,
        "false_block_first_check": dict(sorted(first.items())),
        "false_block": false_block,
    }
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(
        args.mode,
        f"false_pass {len(false_pass)}/{false_n}",
        f"false_block {len(false_block)}/{true_n}",
        dict(first),
    )


pack = load_pack(PACK)


if __name__ == "__main__":
    main()
