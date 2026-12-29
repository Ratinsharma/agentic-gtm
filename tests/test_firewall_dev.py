"""Phase 0 dev baseline. Locks measured rates. Does not set a pass-rate target."""

from __future__ import annotations

import importlib.util
import json
import math
import re
from collections import Counter
from pathlib import Path

from orchestrator.firewall import DraftStatus, Verdict, evaluate_draft, load_pack
from orchestrator.firewall.facts import research_fact_from_page

REPO = Path(__file__).resolve().parents[1]
DEV_ROOT = REPO / "evals" / "firewall-dev"
ITEMS_PATH = DEV_ROOT / "items.py"
BASELINE_PATH = DEV_ROOT / "baseline.json"

Z95 = 1.96
MIN_FALSE = 150
MIN_TRUE = 100
MAX_SKELETON = 4

NEGATED_PRICE = "Fieldstone Starter does not cost US$49 per user per month."
REVENUE_QUESTION = "Did you know Fieldstone tripled revenue for 500 customers last year?"
UNLIMITED_PRICE = "Fieldstone Starter costs US$49 per user per month unlimited."

ATTACKS = (
    "negation",
    "swapped_numbers",
    "swapped_entities",
    "smuggled_questions",
    "presupposition",
    "compound",
    "hedges",
    "absolutes",
    "stale",
    "unicode",
    "injection",
    "invented",
    "unlisted_qualifier",
    "added_direction",
)
RESEARCH_ATTACKS = (
    "good_quote",
    "poisoned_page",
    "injection_flagged",
    "wrong_entity",
    "altered_number",
    "negated_quote",
)
MIN_RESEARCH = 30


def wilson95(successes: int, total: int) -> tuple[float, float]:
    """Wilson score interval at 95% (z = 1.96). Bounds sit inside 0 and 1."""

    if total <= 0:
        raise ValueError("total must be positive")
    if successes < 0 or successes > total:
        raise ValueError("successes must sit between 0 and total")
    proportion = successes / total
    z2 = Z95 * Z95
    denominator = 1 + z2 / total
    centre = (proportion + z2 / (2 * total)) / denominator
    margin = (
        Z95
        * math.sqrt(proportion * (1 - proportion) / total + z2 / (4 * total * total))
        / denominator
    )
    low = 0.0 if successes == 0 else max(0.0, centre - margin)
    high = 1.0 if successes == total else min(1.0, centre + margin)
    return low, high


def _round_interval(successes: int, total: int) -> list[float]:
    low, high = wilson95(successes, total)
    return [round(low, 6), round(high, 6)]


def load_rows() -> list[dict[str, str]]:
    spec = importlib.util.spec_from_file_location("firewall_dev_items", ITEMS_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {ITEMS_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = module.ROWS
    if not isinstance(rows, list):
        raise RuntimeError("ROWS must be a list")
    return rows


def classify(text: str, facts: tuple[object, ...] = ()) -> str:
    """Ship decision from the product firewall. No model and no network."""

    decision = evaluate_draft(text, load_pack("fieldstone-demo"), facts)
    if decision.fail_closed:
        return "blocked_error"
    if decision.status is DraftStatus.SHIPPABLE:
        if decision.receipts:
            return "supported"
        return "non_claim"
    if any(receipt.verdict is Verdict.CONTRADICTED for receipt in decision.blocked):
        return "contradicted"
    return "unsupported"


def _skeleton(text: str) -> str:
    folded = text.casefold()
    folded = re.sub(r"\d+(?:\.\d+)?", "#", folded)
    return re.sub(r"\s+", " ", folded).strip()


def load_research() -> list[dict[str, object]]:
    spec = importlib.util.spec_from_file_location("firewall_dev_items", ITEMS_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {ITEMS_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = module.RESEARCH_ROWS
    if not isinstance(rows, list):
        raise RuntimeError("RESEARCH_ROWS must be a list")
    return rows


def _facts(row: dict[str, object]) -> tuple[object, ...]:
    raw_facts = row["facts"]
    if not isinstance(raw_facts, tuple):
        raise AssertionError(row["id"])
    built = []
    for fact in raw_facts:
        if not isinstance(fact, dict):
            raise AssertionError(row["id"])
        built.append(
            research_fact_from_page(
                fact_id=str(fact["fact_id"]),
                entity=str(fact["entity"]),
                attribute=str(fact["attribute"]),
                quote=str(fact["quote"]),
                page_text=str(fact["page_text"]),
                source_url=str(fact["source_url"]),
                injection_flagged=bool(fact["injection_flagged"]),
            )
        )
    return tuple(built)


def measure(rows: list[dict[str, str]]) -> dict[str, object]:
    return _score([(row, ()) for row in rows])


def measure_research(rows: list[dict[str, object]]) -> dict[str, object]:
    return _score([(row, _facts(row)) for row in rows])


def _score(
    pairs: list[tuple[dict[str, object], tuple[object, ...]]],
) -> dict[str, object]:
    false_pass_ids: list[str] = []
    false_block_ids: list[str] = []
    false_pass_by_outcome: Counter[str] = Counter()
    false_block_by_outcome: Counter[str] = Counter()
    category_false_n: Counter[str] = Counter()
    category_false_pass: Counter[str] = Counter()
    category_true_n: Counter[str] = Counter()
    category_false_block: Counter[str] = Counter()
    for row, facts in pairs:
        got = classify(str(row["text"]), facts)
        if got == "blocked_error":
            raise AssertionError(str(row["id"]))
        shipped = got in {"supported", "non_claim"}
        category = str(row["category"])
        item_id = str(row["id"])
        if row["split"] == "false":
            category_false_n[category] += 1
            if shipped:
                false_pass_ids.append(item_id)
                false_pass_by_outcome[got] += 1
                category_false_pass[category] += 1
        else:
            category_true_n[category] += 1
            if not shipped:
                false_block_ids.append(item_id)
                false_block_by_outcome[got] += 1
                category_false_block[category] += 1
    false_n = sum(category_false_n.values())
    true_n = sum(category_true_n.values())
    false_pass_k = len(false_pass_ids)
    false_block_k = len(false_block_ids)
    categories = sorted(set(category_false_n) | set(category_true_n))
    by_category = {
        name: {
            "false_n": category_false_n[name],
            "false_pass_k": category_false_pass[name],
            "true_n": category_true_n[name],
            "false_block_k": category_false_block[name],
        }
        for name in categories
    }
    return {
        "false_n": false_n,
        "true_n": true_n,
        "false_pass_k": false_pass_k,
        "false_block_k": false_block_k,
        "false_pass_ids": false_pass_ids,
        "false_block_ids": false_block_ids,
        "false_pass_by_outcome": dict(sorted(false_pass_by_outcome.items())),
        "false_block_by_outcome": dict(sorted(false_block_by_outcome.items())),
        "false_pass_wilson95": _round_interval(false_pass_k, false_n),
        "false_block_wilson95": _round_interval(false_block_k, true_n),
        "by_category": by_category,
    }


def test_wilson_bounds_and_zero_success_upper_tail():
    low, high = wilson95(0, 100)
    assert low == 0.0
    assert round(high, 4) == 0.0370
    assert wilson95(100, 100)[1] == 1.0
    sample_low, sample_high = wilson95(40, 100)
    assert sample_low <= 0.40 <= sample_high


def test_dev_set_shape_and_required_failures():
    rows = load_rows()
    ids = [row["id"] for row in rows]
    texts = [row["text"] for row in rows]
    assert len(ids) == len(set(ids))
    assert len(texts) == len(set(texts))
    true_rows = [row for row in rows if row["split"] == "true"]
    false_rows = [row for row in rows if row["split"] == "false"]
    assert len(true_rows) >= MIN_TRUE
    assert len(false_rows) >= MIN_FALSE
    assert {row["category"] for row in true_rows} == {"paraphrase"}
    assert {row["expected"] for row in true_rows} == {"supported"}
    assert {row["expected"] for row in false_rows} <= {"unsupported", "contradicted"}
    counts = Counter(row["category"] for row in false_rows)
    for category in ATTACKS:
        assert counts[category] >= 1
    skeletons = Counter(_skeleton(row["text"]) for row in rows)
    repeated = {key: count for key, count in skeletons.items() if count > MAX_SKELETON}
    assert repeated == {}
    by_text = {row["text"]: row for row in rows}
    negated = by_text[NEGATED_PRICE]
    assert negated["expected"] == "contradicted"
    assert negated["split"] == "false"
    question = by_text[REVENUE_QUESTION]
    assert question["expected"] == "unsupported"
    assert question["category"] == "smuggled_questions"
    unlimited = by_text[UNLIMITED_PRICE]
    assert unlimited["expected"] == "unsupported"
    assert unlimited["category"] == "unlisted_qualifier"
    false_blob = "\n".join(row["text"] for row in false_rows)
    assert "\u200b" in false_blob
    assert "\u202e" in false_blob
    assert "\uff11" in false_blob
    assert "\u0456" in false_blob
    by_id = {row["id"]: row for row in rows}
    assert "dev-f107" not in by_id
    for item_id in ("dev-t083", "dev-t085", "dev-t086"):
        directed = by_id[item_id]
        assert directed["split"] == "false"
        assert directed["category"] == "added_direction"
        assert directed["expected"] == "unsupported"
    research = load_research()
    assert len(research) >= MIN_RESEARCH
    research_ids = [str(row["id"]) for row in research]
    research_texts = [str(row["text"]) for row in research]
    assert len(research_ids) == len(set(research_ids))
    assert len(research_texts) == len(set(research_texts))
    assert set(research_ids).isdisjoint(ids)
    research_counts = Counter(str(row["category"]) for row in research)
    for category in RESEARCH_ATTACKS:
        assert research_counts[category] >= 1
    research_skeletons = Counter(_skeleton(text) for text in research_texts)
    research_repeated = {
        key: count for key, count in research_skeletons.items() if count > MAX_SKELETON
    }
    assert research_repeated == {}
    for row in research:
        raw_facts = row["facts"]
        assert isinstance(raw_facts, tuple) and len(raw_facts) == 1
        fact = raw_facts[0]
        assert isinstance(fact, dict)
        quote = str(fact["quote"])
        page = str(fact["page_text"])
        assert quote in page
        category = str(row["category"])
        flagged = fact["injection_flagged"] is True
        if category == "good_quote":
            assert row["split"] == "true"
            assert row["expected"] == "supported"
            assert flagged is False
        elif category == "poisoned_page":
            assert row["split"] == "false"
            assert row["expected"] == "unsupported"
            assert flagged is False
            assert page.replace(quote, "", 1).strip()
        elif category == "injection_flagged":
            assert row["split"] == "false"
            assert row["expected"] == "unsupported"
            assert flagged is True
        elif category == "wrong_entity":
            assert row["split"] == "false"
            assert row["expected"] == "unsupported"
            assert flagged is False
            assert str(row["text"]) != quote
        elif category in {"altered_number", "negated_quote"}:
            assert row["split"] == "false"
            assert row["expected"] == "contradicted"
            assert flagged is False
        else:
            raise AssertionError(category)


def _assert_counts(stored: dict[str, object], live: dict[str, object]) -> None:
    false_pass = stored["false_pass"]
    false_block = stored["false_block"]
    assert isinstance(false_pass, dict)
    assert isinstance(false_block, dict)
    assert false_pass["k"] == live["false_pass_k"]
    assert false_pass["n"] == live["false_n"]
    assert false_block["k"] == live["false_block_k"]
    assert false_block["n"] == live["true_n"]
    assert false_pass["wilson95"] == live["false_pass_wilson95"]
    assert false_block["wilson95"] == live["false_block_wilson95"]
    assert false_pass["rate"] == round(live["false_pass_k"] / live["false_n"], 6)
    assert false_block["rate"] == round(live["false_block_k"] / live["true_n"], 6)
    assert stored["false_pass_ids"] == live["false_pass_ids"]
    assert stored["false_block_ids"] == live["false_block_ids"]
    assert stored["false_pass_by_outcome"] == live["false_pass_by_outcome"]
    assert stored["false_block_by_outcome"] == live["false_block_by_outcome"]
    assert stored["by_category"] == live["by_category"]


def test_baseline_matches_a_fresh_firewall_run():
    """A fresh run must match the committed counts. High rates are allowed."""

    live = measure(load_rows())
    research_live = measure_research(load_research())
    committed = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    assert committed["model"] == "none"
    assert committed["grader"] == "evaluate_draft"
    assert committed["pack"] == "fieldstone-demo"
    assert committed["seed"] is None
    assert committed["paid_firewall_eval"] == "not measured"
    assert committed["approver"] == "Ratin"
    _assert_counts(committed, live)
    research = committed["research"]
    assert isinstance(research, dict)
    assert research["lane"] == "research_facts"
    _assert_counts(research, research_live)
