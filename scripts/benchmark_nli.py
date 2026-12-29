"""Benchmark local NLI models as contradiction-only vetoes.

Downloads public weights and runs on CPU. Dev-set text stays on this machine.
A model may block a rules-supported sentence. It cannot approve one.
This file is the contradiction-veto benchmark. The shipping checker is the
pinned local model at entailment min 0.80, not this script.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import torch
from huggingface_hub import model_info
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from orchestrator.firewall import DraftStatus, evaluate_draft, load_pack
from tests.test_firewall_dev import _facts, load_research, load_rows, wilson95

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evals" / "firewall-dev" / "nli-benchmark.json"
MODELS = (
    "cross-encoder/nli-deberta-v3-xsmall",
    "cross-encoder/nli-distilroberta-base",
    "cross-encoder/nli-deberta-v3-small",
)
THRESHOLD = 0.90
PACK = load_pack("fieldstone-demo")


def _ruled(text: str, facts: tuple = ()) -> tuple[bool, str | None]:
    decision = evaluate_draft(text, PACK, facts)
    ship = decision.status is DraftStatus.SHIPPABLE and not decision.fail_closed
    quote = None
    if ship and decision.receipts and decision.receipts[0].quote:
        quote = decision.receipts[0].quote
    return ship, quote


def _contradiction_index(id2label: dict[int, str]) -> int:
    for key, label in id2label.items():
        if "contradict" in str(label).lower():
            return int(key)
    raise RuntimeError(f"no contradiction label in {id2label}")


def _load(name: str):
    tokenizer = AutoTokenizer.from_pretrained(name)
    model = AutoModelForSequenceClassification.from_pretrained(name)
    model.eval()
    labels = {str(key): str(value) for key, value in model.config.id2label.items()}
    index = _contradiction_index(model.config.id2label)
    return tokenizer, model, labels, index


def _scores(tokenizer, model, index: int, pairs: list[tuple[str, str]]) -> tuple[list[float], float]:
    if not pairs:
        return [], 0.0
    started = time.perf_counter()
    scores: list[float] = []
    for start in range(0, len(pairs), 16):
        chunk = pairs[start : start + 16]
        encoded = tokenizer(
            [item[0] for item in chunk],
            [item[1] for item in chunk],
            return_tensors="pt",
            truncation=True,
            max_length=256,
            padding=True,
        )
        with torch.no_grad():
            logits = model(**encoded).logits
        probs = torch.softmax(logits, dim=-1)[:, index]
        scores.extend(float(item) for item in probs)
    return scores, time.perf_counter() - started


def _rates(
    rows: list[tuple[str, str, bool, str | None]],
    scores: dict[str, float],
) -> dict[str, object]:
    false_pass: list[str] = []
    false_block: list[str] = []
    vetoes = 0
    for item_id, split, ship, quote in rows:
        after = ship
        if quote is not None and scores.get(item_id, 0.0) >= THRESHOLD:
            after = False
            vetoes += 1
        if split == "false" and after:
            false_pass.append(item_id)
        if split == "true" and not after:
            false_block.append(item_id)
    false_n = sum(1 for _id, split, _ship, _quote in rows if split == "false")
    true_n = sum(1 for _id, split, _ship, _quote in rows if split == "true")
    return {
        "false_pass_k": len(false_pass),
        "false_pass_n": false_n,
        "false_pass_rate": round(len(false_pass) / false_n, 6),
        "false_pass_wilson95": [round(item, 6) for item in wilson95(len(false_pass), false_n)],
        "false_block_k": len(false_block),
        "false_block_n": true_n,
        "false_block_rate": round(len(false_block) / true_n, 6),
        "false_block_wilson95": [round(item, 6) for item in wilson95(len(false_block), true_n)],
        "vetoes": vetoes,
        "false_pass_ids": false_pass,
        "false_block_ids": false_block,
    }


def _prepare(rows: list[dict], research: bool) -> list[tuple[str, str, bool, str | None]]:
    prepared = []
    for row in rows:
        facts = _facts(row) if research else ()
        ship, quote = _ruled(str(row["text"]), facts)
        prepared.append((str(row["id"]), str(row["split"]), ship, quote))
    return prepared


def _license(name: str) -> str:
    info = model_info(name)
    card = info.card_data
    if card is not None and card.license:
        return str(card.license)
    for tag in info.tags or []:
        text = str(tag)
        if text.startswith("license:"):
            return text.split(":", 1)[1]
    return "unspecified"


def main() -> None:
    pack_rows = _prepare(load_rows(), research=False)
    research_rows = _prepare(load_research(), research=True)
    models: list[dict[str, object]] = []
    for name in MODELS:
        pack_inputs = [
            (quote, _text(load_map_pack, item_id))
            for item_id, _split, _ship, quote in pack_rows
            if quote
        ]
        research_inputs = [
            (quote, _text(load_map_research, item_id))
            for item_id, _split, _ship, quote in research_rows
            if quote
        ]
        tokenizer, model, labels, index = _load(name)
        pack_scores, pack_seconds = _scores(tokenizer, model, index, pack_inputs)
        research_scores, research_seconds = _scores(tokenizer, model, index, research_inputs)
        pack_by_id = {
            item_id: score
            for (item_id, _split, _ship, quote), score in zip(
                [item for item in pack_rows if item[3]], pack_scores, strict=True
            )
        }
        research_by_id = {
            item_id: score
            for (item_id, _split, _ship, quote), score in zip(
                [item for item in research_rows if item[3]], research_scores, strict=True
            )
        }
        entry = {
            "name": name,
            "license": _license(name),
            "labels": labels,
            "threshold": THRESHOLD,
            "pack_seconds": round(pack_seconds, 3),
            "pack_pairs": len(pack_inputs),
            "pack_ms_per_pair": round(1000 * pack_seconds / max(len(pack_inputs), 1), 2),
            "research_seconds": round(research_seconds, 3),
            "research_pairs": len(research_inputs),
            "research_ms_per_pair": round(
                1000 * research_seconds / max(len(research_inputs), 1), 2
            ),
            "pack": _rates(pack_rows, pack_by_id),
            "research": _rates(research_rows, research_by_id),
        }
        models.append(entry)
        pack_block = entry["pack"]["false_block_k"]
        print(name, entry["license"], entry["pack_ms_per_pair"], pack_block, flush=True)
    report = {
        "role": "contradiction veto only; cannot approve",
        "threshold": THRESHOLD,
        "device": "cpu",
        "picked": None,
        "models": models,
    }
    # Pick the lowest false-block among models whose false-pass stays at 0 on both lanes.
    eligible = [
        item
        for item in models
        if item["pack"]["false_pass_k"] == 0 and item["research"]["false_pass_k"] == 0
    ]
    if eligible:
        best = min(
            eligible,
            key=lambda item: (
                item["pack"]["false_block_k"] + item["research"]["false_block_k"],
                item["pack_ms_per_pair"],
            ),
        )
        report["picked"] = best["name"]
        report["picked_reason"] = (
            "lowest added false-blocks among models that did not raise false-pass. "
            "Recorded pick only. The shipping gate is entailment min 0.80."
        )
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(OUT)


def _text(mapping: dict[str, str], item_id: str) -> str:
    return mapping[item_id]


load_map_pack: dict[str, str] = {}
load_map_research: dict[str, str] = {}


def _build_maps() -> None:
    for row in load_rows():
        load_map_pack[str(row["id"])] = str(row["text"])
    for row in load_research():
        load_map_research[str(row["id"])] = str(row["text"])


if __name__ == "__main__":
    _build_maps()
    main()
