"""Write one JSON trace per run under ``runs/<run_id>/trace.json``.

The document is validated against ``docs/trace.schema.json`` before it is
written. Cost is a number, or the string ``unknown`` when no price is verified.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from orchestrator.agent.json_schema import validate

_RUN_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}\Z")
_SCHEMA_NAME = "trace.schema.json"


def schema_path() -> Path:
    return Path(__file__).resolve().parents[2] / "docs" / _SCHEMA_NAME


def load_schema() -> dict[str, Any]:
    path = schema_path()
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return loaded


def validate_trace(document: dict[str, Any]) -> None:
    if not isinstance(document, dict):
        raise TypeError("trace must be a JSON object")
    validate(document, load_schema())


def new_trace(
    run_id: str,
    *,
    created_at: str,
    approval_state: str = "not_queued",
    steps: list[dict[str, Any]] | None = None,
    tool_calls: list[dict[str, Any]] | None = None,
    facts: list[dict[str, Any]] | None = None,
    drafts: list[dict[str, Any]] | None = None,
    claims: list[dict[str, Any]] | None = None,
    injection_events: list[dict[str, Any]] | None = None,
    model_ids: dict[str, str] | None = None,
    token_usage: dict[str, int | None] | None = None,
    cost: float | int | str = "unknown",
) -> dict[str, Any]:
    """Build a trace document. Defaults are empty collections and unknown cost."""

    usage: dict[str, int | None] = {
        "input_tokens": None,
        "output_tokens": None,
        "cache_read_tokens": None,
    }
    if token_usage:
        usage.update(token_usage)
    return {
        "run_id": run_id,
        "created_at": created_at,
        "steps": [] if steps is None else steps,
        "tool_calls": [] if tool_calls is None else tool_calls,
        "facts": [] if facts is None else facts,
        "drafts": [] if drafts is None else drafts,
        "claims": [] if claims is None else claims,
        "injection_events": [] if injection_events is None else injection_events,
        "approval_state": approval_state,
        "model_ids": {} if model_ids is None else model_ids,
        "token_usage": usage,
        "cost": cost,
    }


def write_trace(document: dict[str, Any], runs_root: Path) -> Path:
    """Validate and write ``runs_root/<run_id>/trace.json``. Refuses to escape the root."""

    validate_trace(document)
    run_id = document["run_id"]
    if not isinstance(run_id, str) or _RUN_ID_RE.fullmatch(run_id) is None:
        raise ValueError(f"unsafe run_id: {run_id!r}")
    root = Path(runs_root).resolve()
    dest_dir = (root / run_id).resolve()
    if dest_dir.parent != root:
        raise ValueError(f"run_id escapes the runs root: {run_id!r}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "trace.json"
    dest.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return dest


def read_trace(path: Path) -> dict[str, Any]:
    loaded = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("trace file must contain a JSON object")
    validate_trace(loaded)
    return loaded
