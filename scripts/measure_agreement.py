"""Measure paraphrase agreement with a local NLI model already on disk.

No download. ``local_files_only`` is set. Dev text stays on this machine.
The shipped default loads the local model. This script reports both paths.
The off path sets AGTM_NLI_DISABLE=1. The on path uses the cached model.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from orchestrator.firewall.entailment import Agreement, set_agreement_fn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT = ROOT / "evals" / "firewall-dev" / "agreement.json"
MODELS = (
    "cross-encoder/nli-deberta-v3-xsmall",
    "cross-encoder/nli-distilroberta-base",
)
THRESHOLDS = (0.50, 0.80)


def _dev():
    import tests.test_firewall_dev as dev

    return dev


def _label(name: str) -> str:
    lowered = name.lower()
    if "entail" in lowered:
        return "entailment"
    if "contradict" in lowered:
        return "contradiction"
    return "neutral"


def _load(name: str):
    tokenizer = AutoTokenizer.from_pretrained(name, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(name, local_files_only=True)
    model.eval()
    return tokenizer, model


def _bind(tokenizer, model):
    cache: dict[tuple[str, str], Agreement] = {}

    def score(premise: str, hypothesis: str) -> Agreement:
        key = (premise, hypothesis)
        found = cache.get(key)
        if found is not None:
            return found
        encoded = tokenizer(
            premise,
            hypothesis,
            return_tensors="pt",
            truncation=True,
            max_length=256,
        )
        with torch.no_grad():
            logits = model(**encoded).logits[0]
        probs = torch.softmax(logits, dim=-1)
        index = int(torch.argmax(probs))
        label = _label(str(model.config.id2label[index]))
        found = Agreement(
            model=str(model.name_or_path),
            version=str(getattr(model.config, "_commit_hash", None) or "local"),
            label=label,
            score=float(probs[index]),
        )
        cache[key] = found
        return found

    return score


def _rates(dev: object, live: dict[str, object]) -> dict[str, object]:
    false_k = int(live["false_pass_k"])
    false_n = int(live["false_n"])
    block_k = int(live["false_block_k"])
    true_n = int(live["true_n"])
    wilson95 = dev.wilson95
    return {
        "false_pass_k": false_k,
        "false_pass_n": false_n,
        "false_pass_rate": round(false_k / false_n, 6),
        "false_pass_wilson95": [round(item, 6) for item in wilson95(false_k, false_n)],
        "false_block_k": block_k,
        "false_block_n": true_n,
        "false_block_rate": round(block_k / true_n, 6),
        "false_block_wilson95": [round(item, 6) for item in wilson95(block_k, true_n)],
        "false_pass_ids": live["false_pass_ids"],
        "false_block_ids": live["false_block_ids"],
    }


def _untuned_rows() -> list[dict[str, str]]:
    path = ROOT / "evals" / "firewall-dev" / "untuned.py"
    spec = importlib.util.spec_from_file_location("firewall_dev_untuned", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(module.UNTUNED_ROWS)


def _pick(runs: list[dict[str, object]]) -> dict[str, object]:
    def key(run: dict[str, object]) -> tuple[int, int]:
        pack = run["pack"]
        assert isinstance(pack, dict)
        return (int(pack["false_pass_k"]), int(pack["false_block_k"]))

    best = min(runs, key=key)
    return {"model": best["model"], "entail_min": best["entail_min"], "pack": best["pack"]}


def main() -> None:
    os.environ.pop("AGTM_NLI_DIR", None)
    os.environ.pop("AGTM_NLI_MODEL", None)
    os.environ["AGTM_NLI_DISABLE"] = "1"
    dev = _dev()
    untuned = [{**row, "category": "untuned"} for row in _untuned_rows()]
    off = {
        "pack": _rates(dev, dev.measure(dev.load_rows())),
        "research": _rates(dev, dev.measure_research(dev.load_research())),
        "untuned": _rates(dev, dev.measure(untuned)),
    }
    print("off", off["pack"]["false_pass_k"], off["pack"]["false_block_k"], flush=True)
    os.environ.pop("AGTM_NLI_DISABLE", None)
    runs: list[dict[str, object]] = []
    for name in MODELS:
        tokenizer, model = _load(name)
        set_agreement_fn(_bind(tokenizer, model))
        try:
            for threshold in THRESHOLDS:
                os.environ["AGTM_NLI_ENTAIL_MIN"] = str(threshold)
                run = {
                    "model": name,
                    "entail_min": threshold,
                    "pack": _rates(dev, dev.measure(dev.load_rows())),
                    "research_unconfirmed": _rates(dev, dev.measure_research(dev.load_research())),
                    "untuned": _rates(dev, dev.measure(untuned)),
                }
                runs.append(run)
                pack = run["pack"]
                assert isinstance(pack, dict)
                print(name, threshold, pack["false_pass_k"], pack["false_block_k"], flush=True)
        finally:
            set_agreement_fn(None)
            os.environ.pop("AGTM_NLI_ENTAIL_MIN", None)
    payload = {
        "role": "paraphrase ships only when hard checks and entailment agree",
        "device": "cpu",
        "local_files_only": True,
        "model_off": off,
        "runs": runs,
        "picked": _pick(runs),
        "holdout": "not measured",
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
