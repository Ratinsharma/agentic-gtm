"""README measured / not-measured cells, read from committed result files.

No number is typed in the README by hand. ``render_measured_table`` is the
source. A missing firewall results file stays "Not yet run".
"""

from __future__ import annotations

import json
from pathlib import Path

_HELD_OUT = Path("benchmarks/objection-copilot/heldout_paraphrases.v1.results.json")
_FIREWALL_RESULTS = Path("evals/firewall/results")
_CAVEAT = "Synthetic, authored by a coding agent, unreviewed."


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
        return "Not yet run"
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
        f"wrong-card {int(counts['wrong_card'])}; "
        f"refusal on negatives {int(counts['negative_refuse'])} of {out_of_scope} "
        f"({float(metrics['negative_refusal_rate']):.4f}). "
        f"{_CAVEAT} "
        "Source `benchmarks/objection-copilot/heldout_paraphrases.v1.results.json`."
    )
