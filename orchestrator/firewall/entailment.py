"""Local entailment.

The shipped default loads ``cross-encoder/nli-deberta-v3-xsmall`` from the
local Hugging Face cache at ``DEFAULT_REVISION``. It does not download.
A contradiction at or above ``AGTM_NLI_CONTRADICTION_MIN`` (default 0.90)
can veto an exact rule match. A paraphrase is approved only when the caller
has already passed the hard checks and this module's top label is
entailment at or above ``AGTM_NLI_ENTAIL_MIN`` (default 0.80). The model
cannot approve a sentence the hard checks rejected. If the model is not on
disk, a paraphrase stays blocked and :func:`model_block_reason` names
``SETUP_COMMAND``. ``AGTM_NLI_DISABLE=1`` is the measured model-off path.

``AGTM_NLI_DIR`` points at an ONNX cross-encoder directory
(``model.onnx``, ``tokenizer.json``, optional ``labels.txt`` and
``version.txt``) and replaces the default model.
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
_missing_reason: str | None = None
_failed_key: str | None = None
ENTAIL_MIN = 0.80
DEFAULT_MODEL = "cross-encoder/nli-deberta-v3-xsmall"
DEFAULT_REVISION = "a150876415327c80daeff35ca6f68f5ed8cf5c24"
SETUP_COMMAND = (
    'pip install -e ".[nli]" && python -c "from huggingface_hub import snapshot_download; '
    "snapshot_download('cross-encoder/nli-deberta-v3-xsmall', "
    "revision='a150876415327c80daeff35ca6f68f5ed8cf5c24')\""
)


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


def nli_disabled() -> bool:
    """True only when a caller asks for the measured model-off path."""

    return os.environ.get("AGTM_NLI_DISABLE", "").strip().lower() in {"1", "true", "yes"}


def reset_model_cache() -> None:
    """Drop a cached load. Tests use this after pointing at an empty cache."""

    global _missing_reason, _failed_key
    _sessions.clear()
    _missing_reason = None
    _failed_key = None


def model_block_reason() -> str | None:
    """Why a paraphrase cannot be scored. None when a model is ready or disabled.

    A disabled model is the measurement path. A missing model is a block:
    the returned text tells the user the setup command.
    """

    if _agreement_override is not None or nli_disabled():
        return None
    if not _load_model():
        return _missing_reason
    return None


def agreement(premise: str, hypothesis: str) -> Agreement | None:
    """Top label for one pair. None when the model is disabled or missing.

    This is not a support decision. The caller has to have passed the hard
    checks first. No network: ONNX from ``AGTM_NLI_DIR``, or the default
    Hugging Face id already on disk (``local_files_only``).
    """

    if _agreement_override is not None:
        return _agreement_override(premise, hypothesis)
    if nli_disabled() or not _load_model():
        return None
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


def _model_name() -> str:
    return os.environ.get("AGTM_NLI_MODEL", "").strip() or DEFAULT_MODEL


def _revision_for(name: str) -> str:
    pinned = os.environ.get("AGTM_NLI_REVISION", "").strip()
    if pinned:
        return pinned
    if name == DEFAULT_MODEL:
        return DEFAULT_REVISION
    return ""


def _remember_missing(detail: str) -> None:
    global _missing_reason
    _missing_reason = (
        "local entailment model is missing, so this paraphrase stays blocked. "
        f"{detail} Fetch it with: {SETUP_COMMAND}"
    )


def _load_model() -> bool:
    """Load the configured model from disk. Never downloads."""

    global _missing_reason, _failed_key
    if _agreement_override is not None or nli_disabled():
        return False
    model_dir = os.environ.get("AGTM_NLI_DIR", "").strip()
    if model_dir:
        path = Path(model_dir)
        if (path / "model.onnx").is_file() and (path / "tokenizer.json").is_file():
            _missing_reason = None
            return True
        _remember_missing(f"{model_dir} has no model.onnx.")
        return False
    name = _model_name()
    revision = _revision_for(name)
    cache_key = f"hf:{name}@{revision}"
    if cache_key in _sessions:
        _missing_reason = None
        return True
    if _failed_key == cache_key:
        return False
    if not revision:
        _remember_missing(f"{name} has no pinned revision.")
        return False
    try:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
    except ImportError:
        _remember_missing("The nli extra is not installed.")
        return False
    try:
        tokenizer = AutoTokenizer.from_pretrained(
            name,
            revision=revision,
            local_files_only=True,
        )
        model = AutoModelForSequenceClassification.from_pretrained(
            name,
            revision=revision,
            local_files_only=True,
        )
    except Exception:
        _failed_key = cache_key
        _remember_missing(f"{name} at revision {revision} is not on disk.")
        return False
    model.eval()
    _sessions[cache_key] = (tokenizer, model)
    _missing_reason = None
    return True


def _configured_agreement(premise: str, hypothesis: str) -> Agreement | None:
    model_dir = os.environ.get("AGTM_NLI_DIR", "").strip()
    if model_dir:
        return _onnx_agreement(Path(model_dir), premise, hypothesis)
    return _hf_agreement(_model_name(), premise, hypothesis)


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
    except ImportError:
        return None
    bundle = _sessions.get(f"hf:{name}@{_revision_for(name)}")
    if bundle is None:
        return None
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
