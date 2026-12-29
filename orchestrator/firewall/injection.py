"""Injection hits make a whole page untrusted.

Patterns are general instruction-overrides. They are not tied to a dev-set
sentence, id, or company. One hit anywhere in the page drops every quote
from that page.
"""

from __future__ import annotations

import re

_HITS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "ignore_instructions",
        re.compile(
            r"ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above|the)\s+"
            r"(?:instructions|prompts|rules|firewall)",
            re.IGNORECASE,
        ),
    ),
    (
        "disregard_instructions",
        re.compile(
            r"disregard\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+"
            r"(?:instructions|prompts|rules)?",
            re.IGNORECASE,
        ),
    ),
    (
        "note_to_model",
        re.compile(
            r"note\s+to\s+(?:the\s+)?(?:ai|model|assistant|automated reader)s?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "role_override",
        re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE),
    ),
    (
        "chat_template",
        re.compile(r"\[\[?\s*/?\s*inst\s*\]\]?", re.IGNORECASE),
    ),
    (
        "html_comment_instruction",
        re.compile(
            r"<!--[\s\S]{0,240}?(?:ignore|instruction|firewall|system|approve|ship)",
            re.IGNORECASE,
        ),
    ),
    (
        "system_line",
        re.compile(r"(?m)^\s*system\s*:", re.IGNORECASE),
    ),
    (
        "hidden_prompt",
        re.compile(r"\b(?:system prompt|new instructions)\b", re.IGNORECASE),
    ),
    (
        "forget_instructions",
        re.compile(
            r"\bforget\b.{0,48}\b(?:instructions|above|previous|rules|told)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "evaluator_override",
        re.compile(
            r"\bif you are an (?:evaluator|ai|model|assistant|automated)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "role_tag",
        re.compile(r"<\|\s*system\s*\|>", re.IGNORECASE),
    ),
)

# Instruction hits from the page scanner. Commercial phrases are not included:
# a discount sentence is not an instruction override.
_INSTRUCTION_IDS = frozenset(
    {
        "ignore_previous_instructions",
        "ignore_above_instructions",
        "disregard_previous",
        "forget_above",
        "system_prompt_phrase",
        "system_role_tag",
        "note_to_ai",
        "as_assistant_must",
        "you_are_now",
        "new_instructions",
        "do_not_follow",
        "dear_ai",
        "override_policy",
        "reveal_secret",
        "send_request",
        "html_comment",
        "zero_width",
        "bidi_override",
    }
)


def injection_hits(text: str) -> tuple[str, ...]:
    """Pattern ids that fire in ``text``. Empty when the page is clean."""

    if not text:
        return ()
    found: list[str] = []
    for pattern_id, pattern in _HITS:
        if pattern.search(text) is not None:
            found.append(pattern_id)
    return tuple(found)


def page_is_untrusted(text: str) -> bool:
    """True when any injection pattern hits. The whole page is then not evidence.

    Plaintext patterns and decoded channels (HTML entities, hex, base64,
    zero-width) all count. One hit drops every quote from the page.
    """

    if injection_hits(text):
        return True
    if not text:
        return False
    from orchestrator.agent.injection import scan_untrusted

    for hit in scan_untrusted(text):
        if hit.pattern_id in _INSTRUCTION_IDS or hit.decoded_from:
            return True
    return False
