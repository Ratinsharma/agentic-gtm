"""README measured / not-measured cells, read from committed result files.

No number is typed in the README by hand. ``render_measured_table`` and
``render_heldout_framing`` are the source. A missing firewall or normalizer
results file stays "Not yet run".
"""

from __future__ import annotations

import json
from pathlib import Path

_HELD_OUT = Path("benchmarks/objection-copilot/heldout_paraphrases.v1.results.json")
_FIREWALL_RESULTS = Path("evals/firewall/results")
NORMALIZER_RESULTS = Path("benchmarks/objection-copilot/normalizer-results")
_CAVEAT = "Synthetic, authored by a coding agent, unreviewed."
NOT_YET = "Not yet run"


def render_measured_table(root: Path | None = None) -> str:
    base = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    lines = [
        "| What | Result |",
        "| --- | --- |",
        "| Firewall eval (unsupported claims per 100 drafts, and how many the firewall stops) | "
        + _firewall_cell(base)
        + " |",
        "| Held-out objection router | " + _heldout_cell(base) + " |",
    ]
    return "\n".join(lines)


def _firewall_cell(base: Path) -> str:
    folder = base / _FIREWALL_RESULTS
    files = sorted(path.name for path in folder.glob("*.json") if path.is_file())
    if not files:
        return NOT_YET
    return f"See `evals/firewall/results/{files[-1]}`."


def _heldout_cell(base: Path) -> str:
    path = base / _HELD_OUT
    payload = json.loads(path.read_text(encoding="utf-8"))
    metrics = payload["metrics"]
    counts = metrics["counts"]
    in_scope = int(metrics["in_scope"])
    out_of_scope = int(metrics["out_of_scope"])
    return (
        f"top-1 {int(counts['top1'])} of {in_scope} ({float(metrics['top1']):.4f}); "
        f"clarify {int(counts['clarify'])} of {in_scope} ({float(metrics['clarify_rate']):.4f}); "
        f"clarify-gold-category {int(counts['clarify_gold_category'])} of {in_scope} "
        f"({float(metrics['clarify_gold_category_rate']):.4f}); "
        f"wrong-card {int(counts['wrong_card'])}; "
        f"refusal on negatives {int(counts['negative_refuse'])} of {out_of_scope} "
        f"({float(metrics['negative_refusal_rate']):.4f}). "
        f"{_CAVEAT} "
        "Source `benchmarks/objection-copilot/heldout_paraphrases.v1.results.json`."
    )


def render_heldout_framing(root: Path | None = None) -> str:
    """Prose for README and docs. Counts come from the held-out results file."""

    base = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    payload = json.loads((base / _HELD_OUT).read_text(encoding="utf-8"))
    metrics = payload["metrics"]
    counts = metrics["counts"]
    in_scope = int(metrics["in_scope"])
    wrong = int(counts["wrong_card"])
    wrong_word = "wrong card" if wrong == 1 else "wrong cards"
    if _normalizer_cell(base) == NOT_YET:
        normalizer = "whose eval is key-gated and not yet run"
    else:
        normalizer = "whose eval is key-gated; see `agentic-gtm eval` for the latest result"
    return (
        f"On {in_scope} messy synthetic paraphrases (authored by a coding agent, unreviewed) "
        f"the deterministic router gave {wrong} {wrong_word}. "
        f"It answered {int(counts['top1'])} directly, asked to clarify {int(counts['clarify'])}, "
        f"and refused {int(counts['in_scope_refuse'])}. "
        f"It fails safe; coverage is the job of the LLM normalizer at the edge, {normalizer}. "
        "This is a design trade-off, not a success or a failure."
    )


def render_eval_catalog(root: Path | None = None) -> str:
    """One line per eval: name, free or key-gated, latest result or not yet run."""

    base = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    rows = [
        ("firewall eval", "needs key", _firewall_cell(base)),
        ("held-out router", "free", _heldout_short(base)),
        ("llm normalizer", "needs key", _normalizer_cell(base)),
    ]
    return "\n".join(f"{name} | {kind} | {status}" for name, kind, status in rows)


def _heldout_short(base: Path) -> str:
    path = base / _HELD_OUT
    if not path.is_file():
        return NOT_YET
    payload = json.loads(path.read_text(encoding="utf-8"))
    metrics = payload["metrics"]
    counts = metrics["counts"]
    return (
        f"top-1 {int(counts['top1'])} of {int(metrics['in_scope'])}; "
        f"clarify {int(counts['clarify'])}; "
        f"wrong-card {int(counts['wrong_card'])}; "
        f"in-scope refuse {int(counts['in_scope_refuse'])}; "
        f"negative refusal {int(counts['negative_refuse'])} of {int(metrics['out_of_scope'])}"
    )


def _latest_json(folder: Path) -> str | None:
    if not folder.is_dir():
        return None
    files = sorted(path.name for path in folder.glob("*.json") if path.is_file())
    if not files:
        return None
    return files[-1]


def _normalizer_cell(base: Path) -> str:
    name = _latest_json(base / NORMALIZER_RESULTS)
    if name is None:
        return NOT_YET
    return f"See `benchmarks/objection-copilot/normalizer-results/{name}`."
