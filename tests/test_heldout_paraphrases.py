"""The held-out paraphrase file stays frozen, and the committed rates match the script."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from orchestrator.objection_copilot.cards import APPROVED_CARDS
from orchestrator.objection_copilot.service import _contains, _normalise

REPO = Path(__file__).resolve().parents[1]
CORPUS = REPO / "benchmarks" / "objection-copilot" / "heldout_paraphrases.v1.json"
RESULTS = REPO / "benchmarks" / "objection-copilot" / "heldout_paraphrases.v1.results.json"
HARNESS = REPO / "benchmarks" / "objection-copilot" / "measure_heldout.py"


def _load():
    spec = importlib.util.spec_from_file_location("measure_heldout", HARNESS)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_corpus_shape_and_negative_keywords() -> None:
    payload = json.loads(CORPUS.read_text(encoding="utf-8"))
    assert payload["authored_by"] == "grok (xAI coding agent)"
    assert payload["reviewed_by"] == "pending (repo owner)"
    items = payload["items"]
    in_scope = [item for item in items if item["scope"] == "in_scope"]
    negatives = [item for item in items if item["scope"] == "out_of_scope"]
    assert 90 <= len(in_scope) <= 150
    assert len(negatives) >= 20
    module = _load()
    assert payload["sha256"] == module.items_sha256(items)
    for item in negatives:
        folded = _normalise(item["text"])
        for card in APPROVED_CARDS:
            for word in card.keywords:
                assert not _contains(folded, word), f"{item['item_id']} hit {card.objection_id}:{word}"


def test_committed_metrics_match_the_script() -> None:
    module = _load()
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    stored = json.loads(RESULTS.read_text(encoding="utf-8"))
    fresh = module.measure_items(corpus["items"])
    assert stored["corpus_sha256"] == corpus["sha256"]
    assert stored["git_dirty"] is False
    assert stored["metrics"] == fresh
    assert stored["authored_by"] == "grok (xAI coding agent)"
    assert stored["reviewed_by"] == "pending (repo owner)"
    counts = fresh["counts"]
    assert counts["top1"] + counts["clarify"] + counts["wrong_card"] + counts["in_scope_refuse"] == fresh["in_scope"]
    clarify_gold = 0
    for item in corpus["items"]:
        if item["scope"] != "in_scope":
            continue
        route = module.route_text(str(item["text"]))
        if route["outcome"] == "clarify" and route["category"] == item["gold_category"]:
            clarify_gold += 1
    assert counts["clarify_gold_category"] == clarify_gold
    assert fresh["clarify_gold_category_rate"] == clarify_gold / fresh["in_scope"]
    assert fresh["clarify_gold_category_rate"] <= fresh["clarify_rate"]
