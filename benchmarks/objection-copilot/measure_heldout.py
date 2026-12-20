"""Measure objection routing on the frozen paraphrase set.

    python benchmarks/objection-copilot/measure_heldout.py

Deterministic. No model call. The corpus is not retuned from this output.
Cards and the taxonomy are read-only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess  # git only, absolute path, fixed argv # nosec B404
import sys
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from orchestrator.objection_copilot.schemas import ObjectionInput, ObjectionRequest  # noqa: E402
from orchestrator.objection_copilot.service import (  # noqa: E402
    ObjectionCopilot,
    UnsupportedObjectionError,
)

CORPUS_PATH = Path(__file__).resolve().parent / "heldout_paraphrases.v1.json"
RESULTS_PATH = Path(__file__).resolve().parent / "heldout_paraphrases.v1.results.json"
SERVICE_PATH = REPO_ROOT / "orchestrator" / "objection_copilot" / "service.py"
CARDS_PATH = REPO_ROOT / "orchestrator" / "objection_copilot" / "cards.py"

COPILOT = ObjectionCopilot()


def items_sha256(items: Sequence[Mapping[str, object]]) -> str:
    """Hash the items only. Provenance fields sit outside this digest."""

    payload = json.dumps(list(items), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def route_text(text: str) -> dict[str, str]:
    try:
        result = COPILOT.respond(ObjectionRequest(objection=ObjectionInput(text=text)))
    except UnsupportedObjectionError:
        return {"outcome": "refuse", "objection_id": "", "category": ""}
    method = result.classification.match_method
    if method == "clarify":
        return {"outcome": "clarify", "objection_id": "", "category": result.classification.category}
    return {
        "outcome": "route",
        "objection_id": result.classification.objection_id,
        "category": result.classification.category,
    }


def measure_items(items: Sequence[Mapping[str, object]]) -> dict[str, object]:
    routed = [(item, route_text(str(item["text"]))) for item in items]
    in_scope = [(item, route) for item, route in routed if item["scope"] == "in_scope"]
    negatives = [(item, route) for item, route in routed if item["scope"] == "out_of_scope"]
    if not in_scope or not negatives:
        raise ValueError("corpus needs in-scope items and out-of-scope negatives")
    top1 = 0
    clarify = 0
    clarify_gold = 0
    wrong = 0
    refused = 0
    by_id: dict[str, list[bool]] = {}
    by_category: dict[str, list[bool]] = {}
    for item, route in in_scope:
        gold_id = str(item["gold_objection_id"])
        gold_category = str(item["gold_category"])
        outcome = route["outcome"]
        id_hit = outcome == "route" and route["objection_id"] == gold_id
        category_hit = outcome == "route" and route["category"] == gold_category
        by_id.setdefault(gold_id, []).append(id_hit)
        by_category.setdefault(gold_category, []).append(category_hit)
        if id_hit:
            top1 += 1
        elif outcome == "clarify":
            clarify += 1
            # Denominator is every in-scope item, not the clarify subset.
            # Category is Classification.category from the service (clarify is "unresolved").
            if route["category"] == gold_category:
                clarify_gold += 1
        elif outcome == "refuse":
            refused += 1
        elif outcome == "route":
            wrong += 1
        else:
            raise ValueError(f"unknown outcome {outcome}")
    n_in = len(in_scope)
    if top1 + clarify + wrong + refused != n_in:
        raise ValueError("in-scope outcomes do not sum to the in-scope count")
    neg_refuse = sum(1 for _, route in negatives if route["outcome"] == "refuse")
    per_id = {key: _rate(flags) for key, flags in sorted(by_id.items())}
    per_category = {key: _rate(flags) for key, flags in sorted(by_category.items())}
    return {
        "in_scope": n_in,
        "out_of_scope": len(negatives),
        "top1": top1 / n_in,
        "clarify_rate": clarify / n_in,
        "clarify_gold_category_rate": clarify_gold / n_in,
        "wrong_card_rate": wrong / n_in,
        "in_scope_refusal_rate": refused / n_in,
        "negative_refusal_rate": neg_refuse / len(negatives),
        "per_objection_id_recall": per_id,
        "per_category_recall": per_category,
        "counts": {
            "top1": top1,
            "clarify": clarify,
            "clarify_gold_category": clarify_gold,
            "wrong_card": wrong,
            "in_scope_refuse": refused,
            "negative_refuse": neg_refuse,
        },
    }


def _rate(flags: Sequence[bool]) -> float:
    if not flags:
        return 0.0
    return sum(1 for flag in flags if flag) / len(flags)


def git_state(repo: Path) -> tuple[str, bool]:
    git = shutil.which("git")
    if git is None:
        return "unknown", True
    try:
        sha = subprocess.run(  # fixed argv; absolute git from shutil.which # nosec B603
            [git, "rev-parse", "HEAD"],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        dirty = subprocess.run(  # fixed argv; absolute git from shutil.which # nosec B603
            [git, "status", "--porcelain"],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown", True
    return sha or "unknown", bool(dirty)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=CORPUS_PATH)
    parser.add_argument("--out", type=Path, default=RESULTS_PATH)
    parser.add_argument("--date", default=date.today().isoformat())
    args = parser.parse_args(list(argv) if argv is not None else None)
    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    if not isinstance(corpus, dict) or not isinstance(corpus.get("items"), list):
        print("corpus must be an object with an items list")
        return 2
    items = corpus["items"]
    digest = items_sha256(items)
    if corpus.get("sha256") != digest:
        print("corpus sha256 does not match the items")
        return 2
    metrics = measure_items(items)
    sha, dirty = git_state(REPO_ROOT)
    payload = {
        "authored_by": corpus.get("authored_by"),
        "cards_py_sha256": file_sha256(CARDS_PATH),
        "command": f"python benchmarks/objection-copilot/measure_heldout.py --date {args.date}",
        "corpus": str(args.corpus.relative_to(REPO_ROOT)).replace("\\", "/"),
        "corpus_sha256": digest,
        "git_dirty": dirty,
        "git_sha": sha,
        "measured_on": args.date,
        "metrics": metrics,
        "reviewed_by": corpus.get("reviewed_by"),
        "service_py_sha256": file_sha256(SERVICE_PATH),
    }
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print(
        "top1={top1:.4f} clarify={clarify_rate:.4f} "
        "clarify_gold_category={clarify_gold_category_rate:.4f} "
        "wrong={wrong_card_rate:.4f} "
        "negative_refusal={negative_refusal_rate:.4f}".format(**metrics)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
