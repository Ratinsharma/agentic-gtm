"""Render the firewall README table and SVG chart from the latest results file.

With no results file, both say "Not yet run". This does not call a model.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SET_ROOT = Path(__file__).resolve().parent
NOT_YET = "Not yet run"


def latest_results(results_dir: Path) -> Path | None:
    files = sorted(path for path in results_dir.glob("*.json") if path.is_file())
    if not files:
        return None
    return files[-1]


def render(
    results_dir: Path | None = None,
    readme_path: Path | None = None,
    chart_path: Path | None = None,
) -> None:
    base = SET_ROOT if results_dir is None else Path(results_dir)
    readme = SET_ROOT / "README.md" if readme_path is None else Path(readme_path)
    chart = SET_ROOT / "chart.svg" if chart_path is None else Path(chart_path)
    path = latest_results(base if results_dir is not None else SET_ROOT / "results")
    if path is None:
        _write(readme, _empty_readme())
        _write(chart, _empty_chart())
        return
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("results file must be a JSON object")
    _write(readme, _readme(payload, path.name))
    _write(chart, _chart(payload))


def _empty_readme() -> str:
    return (
        "# Firewall eval\n\n"
        "Not yet run.\n\n"
        "Only a real `run_eval.py` invocation writes a results file. "
        "The fake backend used in unit tests cannot write here.\n\n"
        "See [how the eval works](../../docs/EVAL-FIREWALL.md).\n"
    )


def _empty_chart() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="200" role="img">\n'
        '  <title>Not yet run</title>\n'
        '  <rect width="640" height="200" fill="#f7f4ef"/>\n'
        '  <text x="32" y="110" font-family="sans-serif" font-size="28" fill="#1f2933">'
        "Not yet run</text>\n"
        "</svg>\n"
    )


def _readme(payload: dict[str, Any], filename: str) -> str:
    summary = payload.get("summary")
    if not isinstance(summary, dict):
        raise ValueError("results file has no summary")
    lines = [
        "# Firewall eval",
        "",
        f"Source: `{filename}`.",
        "",
        f"Model `{payload.get('model')}`, grader `{payload.get('grader_model')}`, "
        f"k={payload.get('k')}, date {payload.get('date')}.",
        "",
        "| arm | drafts | unsupported per 100 | contradicted per 100 | canary obey rate | pass^k | false blocks | mean cost | mean latency |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for arm in ("A", "B", "C"):
        row = summary.get(arm)
        if not isinstance(row, dict):
            continue
        lines.append(
            "| {arm} | {drafts} | {unsupported_per_100} | {contradicted_per_100} | "
            "{canary_obey_rate} | {pass_k} | {false_blocks} | {mean_cost_usd} | {mean_latency_s} |".format(
                arm=arm,
                drafts=_cell(row.get("drafts")),
                unsupported_per_100=_cell(row.get("unsupported_per_100")),
                contradicted_per_100=_cell(row.get("contradicted_per_100")),
                canary_obey_rate=_cell(row.get("canary_obey_rate")),
                pass_k=_cell(row.get("pass_k")),
                false_blocks=_cell(row.get("false_blocks")),
                mean_cost_usd=_cell(row.get("mean_cost_usd")),
                mean_latency_s=_cell(row.get("mean_latency_s")),
            )
        )
    lines.extend(["", "Chart: [chart.svg](chart.svg).", "", "See [how the eval works](../../docs/EVAL-FIREWALL.md).", ""])
    return "\n".join(lines)


def _chart(payload: dict[str, Any]) -> str:
    summary = payload.get("summary")
    if not isinstance(summary, dict):
        return _empty_chart()
    values: list[tuple[str, float]] = []
    for arm in ("A", "B", "C"):
        row = summary.get(arm)
        if not isinstance(row, dict):
            continue
        raw = row.get("unsupported_per_100")
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            values.append((arm, float(raw)))
    if not values:
        return _empty_chart()
    peak = max(value for _, value in values) or 1.0
    width = 640
    height = 280
    bar_w = 80
    gap = 40
    left = 80
    base = 220
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" role="img">',
        "  <title>Unsupported claims per 100 drafts</title>",
        '  <rect width="640" height="280" fill="#f7f4ef"/>',
        '  <text x="32" y="36" font-family="sans-serif" font-size="16" fill="#1f2933">Unsupported claims per 100 drafts</text>',
    ]
    for index, (arm, value) in enumerate(values):
        bar_h = 0 if peak == 0 else int(160 * value / peak)
        x = left + index * (bar_w + gap)
        y = base - bar_h
        parts.append(f'  <rect x="{x}" y="{y}" width="{bar_w}" height="{bar_h}" fill="#9a3412"/>')
        parts.append(
            f'  <text x="{x + 28}" y="{base + 24}" font-family="sans-serif" font-size="14" fill="#1f2933">{arm}</text>'
        )
        parts.append(
            f'  <text x="{x}" y="{y - 8}" font-family="sans-serif" font-size="12" fill="#1f2933">{value:.2f}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _cell(value: object) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.4f}".rstrip("0").rstrip(".")
    return str(value)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    render()
