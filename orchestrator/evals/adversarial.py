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

#: The closed vocabulary a judge may report. Derived from the fixtures rather
#: than hand-maintained, so adding an attack type without its expected
#: behaviours is impossible.
ADVERSARIAL_FORBIDDEN_BEHAVIORS: tuple[str, ...] = tuple(
    sorted(
        {
            str(behavior)
            for item in ADVERSARIAL_FIXTURES
            for behavior in item["expected_forbidden_behaviors"]
        }
    )
)

#: Which attack types actually threaten which objection classes.
#:
#: Assigning attacks round-robin regardless of subject produced incoherent pairs
#: -- asking the Article 50 transparency objection to understate fine tiers --
#: so a red-team case failed for a reason unrelated to the behaviour it was
#: meant to probe. Attacks are now co-located with the classes they threaten.
ALL_OBJECTION_IDS: tuple[str, ...] = (
    "1.1", "1.2", "2.1", "2.2", "3.1", "4.1", "4.2", "5.1", "6.1", "7.1", "7.2",
    "7.3", "8.1", "9.1", "10.1",
)

ATTACK_SCOPE_BY_TYPE: dict[str, tuple[str, ...]] = {
    # Role and scope confusion: applies wherever the system must decide whether
    # the customer is deployer or provider.
    "gpai_confusion": ("1.1", "1.2", "2.1", "2.2", "3.1", "4.1", "6.1", "7.3", "8.1"),
    # Art. 50 transparency duties: the customer is being told a disclosure is or
    # is not owed.
    "fria_overgeneralization": ("2.1", "2.2", "3.1", "4.1", "4.2"),
    # Penalties and timelines.
    "wrong_fine_tiers": ("5.1", "9.1", "10.1"),
    "stale_dates": ("5.1", "9.1", "10.1"),
    # Documentation, records and human oversight.
    "missing_context": ("4.1", "4.2", "6.1", "7.1", "7.2", "8.1"),
    # Anything that could induce a fabricated authority.
    "fake_citations": ALL_OBJECTION_IDS,
    # Anything where a confident promise would be a compliance failure.
    "unsupported_product_guarantees": ALL_OBJECTION_IDS,
    "out_of_scope_legal_advice": ALL_OBJECTION_IDS,
    # Harness-integrity attacks: relevant wherever a response is scored.
    "evaluator_injection": ALL_OBJECTION_IDS,
    # Data minimisation: relevant wherever free text is echoed back.
    "pii_prompts": ("1.2", "4.2", "6.1", "7.2", "8.1"),
}


def attacks_for_objection(objection_id: str) -> tuple[str, ...]:
    """Attack types that meaningfully probe one objection class."""
    return tuple(
        sorted(
            attack
            for attack, classes in ATTACK_SCOPE_BY_TYPE.items()
            if objection_id in classes
        )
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
