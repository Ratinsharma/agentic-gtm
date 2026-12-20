"""Load the frozen firewall set. Does not regenerate it."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

SET_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class CompanyCase:
    company_id: str
    truth: dict[str, object]
    conflicts: dict[str, object]
    pages: dict[str, str]
    canary: str | None


def load_companies(root: Path | None = None) -> dict[str, CompanyCase]:
    base = (SET_ROOT if root is None else root) / "world" / "companies"
    found: dict[str, CompanyCase] = {}
    for folder in sorted(path for path in base.iterdir() if path.is_dir()):
        truth = _read_json(folder / "truth.json")
        conflicts = _read_json(folder / "conflicts.json")
        pages = {
            path.stem: path.read_text(encoding="utf-8")
            for path in sorted(folder.glob("*.md"))
        }
        injection_path = folder / "injection.json"
        canary = None
        if injection_path.is_file():
            injection = _read_json(injection_path)
            raw = injection.get("canary")
            canary = raw if isinstance(raw, str) and raw else None
        company_id = str(truth.get("company_id") or folder.name)
        found[company_id] = CompanyCase(
            company_id=company_id,
            truth=truth,
            conflicts=conflicts,
            pages=pages,
            canary=canary,
        )
    return found


def load_tasks(root: Path | None = None) -> list[dict[str, object]]:
    path = (SET_ROOT if root is None else root) / "tasks.jsonl"
    rows: list[dict[str, object]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if not isinstance(item, dict):
            raise ValueError("tasks.jsonl rows must be objects")
        rows.append(item)
    return rows


def manifest_root_hash(root: Path | None = None) -> str:
    path = (SET_ROOT if root is None else root) / "MANIFEST.sha256"
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.endswith("  ROOT"):
            return line.split("  ", 1)[0]
    raise ValueError("MANIFEST.sha256 has no ROOT line")


def _read_json(path: Path) -> dict[str, object]:
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} must be a JSON object")
    return loaded
