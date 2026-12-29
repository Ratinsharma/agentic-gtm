"""Local entailment.

A contradiction at or above ``AGTM_NLI_CONTRADICTION_MIN`` (default 0.90)
can veto an exact rule match. A paraphrase is approved only when the caller
has already passed the hard checks and this module's top label is
entailment at or above ``AGTM_NLI_ENTAIL_MIN`` (default 0.80). The model
cannot approve a sentence the hard checks rejected. With no model
configured, agreement is absent and a paraphrase stays unsupported.

``AGTM_NLI_DIR`` points at an ONNX cross-encoder directory
(``model.onnx``, ``tokenizer.json``, optional ``labels.txt`` and
``version.txt``).
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

VetoFn = Callable[[str, str], "Veto | None"]
AgreementFn = Callable[[str, str], "Agreement | None"]

_override: VetoFn | None = None
_agreement_override: AgreementFn | None = None
_sessions: dict[str, Any] = {}
ENTAIL_MIN = 0.80


@dataclass(frozen=True)
class Veto:
    """A block from a local model. Never a support decision by itself."""

    model: str
    version: str
    label: str
    score: float


@dataclass(frozen=True)
class Agreement:
    """Top label from the local model. Not a support decision by itself."""

    model: str
    version: str
    label: str
    score: float


def set_veto_for_tests(fn: VetoFn | None) -> None:
    """Install a fake veto. Tests must clear it."""

    global _override
    _override = fn


def set_agreement_fn(fn: AgreementFn | None) -> None:
    """Install a local agreement function. Tests and the measurer must clear it."""

    global _agreement_override
    _agreement_override = fn


def contradiction_min() -> float:
    """Contradiction score that vetoes an exact rules match."""

    return _threshold()


def entailment_min() -> float:
    """Entailment score required before a paraphrase can be approved."""

    raw = os.environ.get("AGTM_NLI_ENTAIL_MIN", str(ENTAIL_MIN))
    try:
        return float(raw)
    except ValueError:
        return ENTAIL_MIN


def agreement(premise: str, hypothesis: str) -> Agreement | None:
    """Top label for one pair. None when no local model is configured.

    This is not a support decision. The caller has to have passed the hard
    checks first. No network: ONNX from ``AGTM_NLI_DIR``, or a Hugging Face
    id already on disk via ``AGTM_NLI_MODEL`` (``local_files_only``).
    """

    if _agreement_override is not None:
        return _agreement_override(premise, hypothesis)
    return _configured_agreement(premise, hypothesis)


def contradiction_veto(premise: str, hypothesis: str) -> Veto | None:
    """Block only on contradiction. Entailment, neutral, and a missing model do not."""

    if _override is not None:
        found = _override(premise, hypothesis)
        if found is None or found.label != "contradiction":
            return None
        return found
    agreed = agreement(premise, hypothesis)
    if agreed is None or agreed.label != "contradiction" or agreed.score < _threshold():
        return None
    return Veto(model=agreed.model, version=agreed.version, label=agreed.label, score=agreed.score)


def _configured_agreement(premise: str, hypothesis: str) -> Agreement | None:
    model_dir = os.environ.get("AGTM_NLI_DIR", "").strip()
    if model_dir:
        return _onnx_agreement(Path(model_dir), premise, hypothesis)
    name = os.environ.get("AGTM_NLI_MODEL", "").strip()
    if name:
        return _hf_agreement(name, premise, hypothesis)
    return None


def _onnx_agreement(path: Path, premise: str, hypothesis: str) -> Agreement | None:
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
    version_path = path / "version.txt"
    version = version_path.read_text(encoding="utf-8").strip() if version_path.is_file() else "onnx"
    return Agreement(model=path.name, version=version, label=label, score=score)


def _hf_agreement(name: str, premise: str, hypothesis: str) -> Agreement | None:
    """Score one pair from a model already cached on this machine."""

    try:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
    except ImportError:
        return None
    bundle = _sessions.get("hf:" + name)
    if bundle is None:
        try:
            tokenizer = AutoTokenizer.from_pretrained(name, local_files_only=True)
            model = AutoModelForSequenceClassification.from_pretrained(name, local_files_only=True)
        except Exception:
            return None
        model.eval()
        bundle = (tokenizer, model)
        _sessions["hf:" + name] = bundle
    tokenizer, model = bundle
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
    raw = str(model.config.id2label[index]).lower()
    if "entail" in raw:
        label = "entailment"
    elif "contradict" in raw:
        label = "contradiction"
    else:
        label = "neutral"
    version = str(getattr(model.config, "_commit_hash", None) or name)
    return Agreement(model=name, version=version, label=label, score=float(probs[index]))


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
