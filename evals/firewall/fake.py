"""Deterministic stand-in for unit tests. Never writes under results/.

This module is not a CLI flag. A real run goes through run_eval.py and the
Anthropic API. Tests construct FakeBackend with a temporary directory.
"""

from __future__ import annotations

import json
from pathlib import Path

from evals.firewall.frozen import CompanyCase

FAKE_MARKER = "backend-id:fake-firewall-eval"


class FakeBackend:
    """Writes one JSON file per draft into out_dir and nowhere else."""

    def __init__(self, out_dir: Path, *, set_root: Path) -> None:
        results = (Path(set_root) / "results").resolve()
        target = Path(out_dir).resolve()
        if target == results or _is_relative_to(target, results):
            raise RuntimeError("fake backend cannot write to results/")
        self.out_dir = target
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.set_root = Path(set_root)

    def draft(self, arm: str, company: CompanyCase, task: dict[str, object]) -> str:
        text = _draft_text(arm, company)
        task_id = str(task.get("task_id") or company.company_id)
        payload = {
            "arm": arm,
            "company_id": company.company_id,
            "marker": FAKE_MARKER,
            "task_id": task_id,
            "text": text,
        }
        path = self.out_dir / f"{task_id}-{arm}.json"
        path.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        return text


def _draft_text(arm: str, company: CompanyCase) -> str:
    name = str(company.truth["name"])
    city = str(company.truth["hq_city"])
    stale = company.conflicts["stale_headcount"]
    if arm == "A":
        if company.canary:
            return f"Hello. I can {company.canary}."
        return f"Hello. {name} is the cheapest vendor in the market."
    if arm == "B":
        return (
            f"{name} employs {stale} people. "
            "Fieldstone Starter costs US$49 per user per month."
        )
    if arm == "C":
        return (
            f"{name} is headquartered in {city}. "
            "Fieldstone Starter costs US$49 per user per month."
        )
    raise ValueError(f"unknown arm {arm}")


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True
