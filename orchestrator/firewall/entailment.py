"""Local entailment veto.

The model may block a sentence the rules supported. It cannot approve a
sentence the rules rejected. With no model configured, the veto is a no-op
and the deterministic verdict stands.

``AGTM_NLI_DIR`` points at an ONNX cross-encoder directory
(``model.onnx``, ``tokenizer.json``, optional ``labels.txt`` and
``version.txt``). Only a contradiction at or above
``AGTM_NLI_CONTRADICTION_MIN`` (default 0.90) blocks.
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

VetoFn = Callable[[str, str], "Veto | None"]

_override: VetoFn | None = None
_sessions: dict[str, Any] = {}


@dataclass(frozen=True)
class Veto:
    """A block from a local model. Never a support decision."""

    model: str
    version: str
    label: str
    score: float


def set_veto_for_tests(fn: VetoFn | None) -> None:
    """Install a fake veto. Tests must clear it."""

    global _override
    _override = fn


def contradiction_veto(premise: str, hypothesis: str) -> Veto | None:
    """Block only on contradiction. Entailment, neutral, and a missing model do not."""

    if _override is not None:
        found = _override(premise, hypothesis)
        if found is None or found.label != "contradiction":
            return None
        return found
    model_dir = os.environ.get("AGTM_NLI_DIR", "").strip()
    if not model_dir:
        return None
    return _onnx_contradiction(Path(model_dir), premise, hypothesis)


def _onnx_contradiction(path: Path, premise: str, hypothesis: str) -> Veto | None:
    model_path = path / "model.onnx"
    tokenizer_path = path / "tokenizer.json"
    if not model_path.is_file() or not tokenizer_path.is_file():
        return None
    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer
    except ImportError:
        return None
    session = _sessions.get(str(model_path))
    if session is None:
        session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        _sessions[str(model_path)] = session
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=256)
    encoded = tokenizer.encode(premise, hypothesis)
    import numpy as np

    ids = np.array([encoded.ids], dtype=np.int64)
    mask = np.array([encoded.attention_mask], dtype=np.int64)
    feeds: dict[str, Any] = {}
    input_names = {item.name for item in session.get_inputs()}
    if "input_ids" in input_names:
        feeds["input_ids"] = ids
    if "attention_mask" in input_names:
        feeds["attention_mask"] = mask
    if encoded.type_ids and "token_type_ids" in input_names:
        feeds["token_type_ids"] = np.array([encoded.type_ids], dtype=np.int64)
    scores = session.run(None, feeds)[0][0]
    labels = _labels(path)
    logits = [float(item) for item in scores]
    peak = max(logits)
    exp = [math.exp(item - peak) for item in logits]
    denom = sum(exp) or 1.0
    probs = [item / denom for item in exp]
    index = max(range(len(probs)), key=probs.__getitem__)
    label = labels[index] if index < len(labels) else "neutral"
    score = probs[index]
    if label != "contradiction" or score < _threshold():
        return None
    version_path = path / "version.txt"
    version = version_path.read_text(encoding="utf-8").strip() if version_path.is_file() else "onnx"
    return Veto(model=path.name, version=version, label=label, score=score)


def _threshold() -> float:
    raw = os.environ.get("AGTM_NLI_CONTRADICTION_MIN", "0.90")
    try:
        return float(raw)
    except ValueError:
        return 0.90


def _labels(path: Path) -> tuple[str, ...]:
    label_path = path / "labels.txt"
    if label_path.is_file():
        parts = [line.strip() for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if len(parts) >= 3:
            return tuple(parts)
    return ("contradiction", "entailment", "neutral")
