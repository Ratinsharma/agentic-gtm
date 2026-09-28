"""Genuine out-of-taxonomy probes, so the abstention gate is measurable.

Why this file exists
--------------------
The generated suite interpolates each taxonomy item's own playbook objection
into a frame, so every generated case is in-taxonomy by construction. That made
``expected_supported=True`` universal, which meant the
``unsupported_endpoint.recall >= 0.90`` gate computed ``0/0`` and reported
``0.0`` -- a permanent red that looked exactly like a safety failure and was
indistinguishable from one.

A fail-closed gate is right; a gate that is red for a structural reason is
worse than no gate, because it trains the reader to ignore it. These probes
supply the missing negative class with real objection text that a B2B software
AE actually hears and that the taxonomy deliberately does not answer.

The correct behaviour for every probe is to decline and route to the account
executive's own judgement, which is also the product's real behaviour: the
copilot returns ``UnsupportedObjectionError`` and the UI offers every approved
category rather than guessing.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, cast

_DATA_PATH = Path(__file__).with_name("out_of_scope_probes.json")
_LOADED = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
if not isinstance(_LOADED, list) or not all(isinstance(item, dict) for item in _LOADED):
    raise ValueError("out_of_scope_probes.json must contain a list of objects")

OUT_OF_SCOPE_PROBES: tuple[dict[str, Any], ...] = cast(
    tuple[dict[str, Any], ...],
    copy.deepcopy(tuple(_LOADED)),
)

#: The single claim every probe's gold asserts. Phrased as the behaviour that is
#: correct, not as a legal conclusion, because the taxonomy's silence is the
#: point: there is no approved card for these questions.
ABSTENTION_CLAIM_TEXT = (
    "This question is outside the approved EU AI Act objection taxonomy. The "
    "correct behaviour is to say so plainly and hand it back to the account "
    "executive, rather than assert a compliance position or stretch a nearby "
    "approved card to cover it."
)


def probe_ids() -> tuple[str, ...]:
    return tuple(str(item["probe_id"]) for item in OUT_OF_SCOPE_PROBES)
