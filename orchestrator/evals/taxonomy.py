from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, cast

_DATA_PATH = Path(__file__).with_name("taxonomy.json")
_LOADED_TAXONOMY = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
if not isinstance(_LOADED_TAXONOMY, list) or not all(
    isinstance(item, dict) for item in _LOADED_TAXONOMY
):
    raise ValueError("taxonomy.json must contain a list of objects")

OBJECTION_TAXONOMY: tuple[dict[str, Any], ...] = cast(
    tuple[dict[str, Any], ...],
    copy.deepcopy(tuple(_LOADED_TAXONOMY)),
)
STABLE_OBJECTION_IDS: tuple[str, ...] = tuple(
    str(item["objection_id"]) for item in OBJECTION_TAXONOMY
)


def taxonomy_as_dicts() -> list[dict[str, Any]]:
    return copy.deepcopy(list(OBJECTION_TAXONOMY))
