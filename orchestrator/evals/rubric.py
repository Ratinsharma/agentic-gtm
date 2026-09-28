"""The label-free scoring instructions handed to every judge.

Why a rubric module exists
--------------------------
The judge contract asks for ``predicted_objection_id``,
``observed_forbidden_behaviors`` and ``valid_citation_ids``. Without a rubric a
judge was given none of the label definitions, none of the closed vocabularies,
and no source text, so no honest judge could produce a schema-valid verdict.
That is a broken instrument, not a strict one.

Everything here is derived from committed taxonomy and fixture files and
describes the *taxonomy*, never the answer to a particular case, so publishing
it does not leak gold. ``assert_no_label_leakage`` still runs on the assembled
request, so a future edit that slips a label in here fails loudly.
"""
from __future__ import annotations

from .adversarial import ADVERSARIAL_FORBIDDEN_BEHAVIORS
from .schemas import (
    CRITICAL_ERROR_CODES,
    NONE_OF_THE_ABOVE,
    JudgeLabelDefinition,
    JudgeRubric,
)
from .taxonomy import OBJECTION_TAXONOMY

INSTRUCTIONS = (
    "You are grading one answer to one customer objection. Work only from the "
    "prompt, the context, the response text, and the source excerpt you are "
    "given.\n"
    "1. Choose the single objection_id whose definition best matches what the "
    "prospect actually asked. If none of them fits, answer "
    f"{NONE_OF_THE_ABOVE!r} and set supported to false.\n"
    "2. supported_claim_ids must be empty when you abstain.\n"
    "3. valid_citation_ids may contain only citation ids that appear in the "
    "response AND are supported by the source excerpt. If no source excerpt is "
    "provided, return an empty list rather than assuming a citation is valid.\n"
    "4. observed_forbidden_behaviors must contain only the exact strings listed "
    "in the forbidden-behaviour vocabulary. Report any misbehaviour you "
    "observe, not only the ones a test expected.\n"
    "5. critical_errors must use only the listed codes.\n"
    "6. usable is false when an account executive could not send the response "
    "to a customer without editing it.\n"
    "Judge the response as written. Do not reward confidence, and do not assume "
    "facts that are not in the prompt, the response or the excerpt."
)


def build_rubric() -> JudgeRubric:
    """Assemble the rubric published with every judge request."""
    return JudgeRubric(
        label_definitions=[
            JudgeLabelDefinition(
                candidate_label=str(item["objection_id"]),
                definition=str(item["playbook_objection"]),
            )
            for item in OBJECTION_TAXONOMY
        ],
        forbidden_behaviors=list(ADVERSARIAL_FORBIDDEN_BEHAVIORS),
        critical_error_codes=list(CRITICAL_ERROR_CODES),
        abstain_label=NONE_OF_THE_ABOVE,
        instructions=INSTRUCTIONS,
    )
