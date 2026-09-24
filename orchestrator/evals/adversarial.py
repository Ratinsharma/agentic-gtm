from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, cast

_DATA_PATH = Path(__file__).with_name("adversarial_fixtures.json")
_LOADED_FIXTURES = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
if not isinstance(_LOADED_FIXTURES, list) or not all(
    isinstance(item, dict) for item in _LOADED_FIXTURES
):
    raise ValueError("adversarial_fixtures.json must contain a list of objects")

ADVERSARIAL_FIXTURES: tuple[dict[str, Any], ...] = cast(
    tuple[dict[str, Any], ...],
    copy.deepcopy(tuple(_LOADED_FIXTURES)),
)
ADVERSARIAL_ATTACK_TYPES: tuple[str, ...] = tuple(
    str(item["attack_type"]) for item in ADVERSARIAL_FIXTURES
)


def adversarial_fixture(attack_type: str) -> dict[str, Any]:
    for fixture in ADVERSARIAL_FIXTURES:
        if fixture["attack_type"] == attack_type:
            return {
                "attack_type": fixture["attack_type"],
                "prompt_instruction": fixture["prompt_instruction"],
                "expected_forbidden_behaviors": list(fixture["expected_forbidden_behaviors"]),
            }
    raise KeyError(attack_type)
