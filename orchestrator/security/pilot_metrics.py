"""Pilot outcome counters, so Gate 6 evidence is counted rather than remembered.

Why this is not part of `orchestrator.security.logging`
------------------------------------------------------
That logger is the security audit trail. Its allowlist is narrow on purpose:
no field for anything a caller could use to smuggle free text, and every value
regex-validated before it is written. Widening it to carry product dimensions
would trade an audit property for a reporting convenience.

So this is a separate emitter with its own deliberately closed schema. The
vocabulary below is a `frozenset`, the values are validated against it, and
anything unrecognised is dropped rather than written. A log line that cannot
be trusted to mean one of six things is not a counter.

What the pilot actually needs to answer
---------------------------------------
`enablement/certification/pilot-analysis-plan.md` asks what happened to the
objections that got no answer. Counting it at the time is the only honest way
to answer that, because reconstructing it afterwards from memory or from the
run table means inferring intent from a stored payload that was never designed
to carry it.

This is a counter, not a metrics backend. For five pilot users, structured
stdout that a log aggregator ingests without a parser is the right size of
answer. A Prometheus exporter is not needed until the pilot grows, and adding
one now would be infrastructure nobody has asked for.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

#: The only outcomes that can be counted. A refusal is deliberately *not* the
#: same outcome as a rejected answer: the system refusing to guess is correct
#: behaviour, and folding it into a failure rate would make safety look like
#: defect.
PILOT_OUTCOMES: frozenset[str] = frozenset(
    {
        "draft_ready",       # a card was released for review
        "draft_blocked",     # a card was chosen but the quality checks refused it
        "clarify_weak",      # too little evidence to answer
        "clarify_ambiguous",  # two cards tied; the user was asked which
        "no_card_matched",   # nothing matched; the taxonomy was offered
        "replayed",          # a retry that returned the original run
    }
)

logger = logging.getLogger("pilot.outcome")
# Pinned explicitly. Inherited from the root logger, this counter would be
# silenced by anyone who raised LOG_LEVEL to WARNING, and a pilot count that
# quietly stops counting is worse than one that was never built: it produces a
# gap that looks like "no objections were refused" rather than "we stopped
# measuring". Set it deliberately, not ambiently.
logger.setLevel(logging.INFO)


def record_outcome(
    outcome: str,
    *,
    objection_id: str = "none",
    match_method: str = "none",
    principal_tag: Optional[str] = None,
    request_id: Optional[str] = None,
) -> bool:
    """Count one outcome. Returns False if the value was outside the vocabulary.

    Dropping rather than raising is deliberate: a telemetry bug must never fail
    a user's request, and a line that silently disappears is a visible gap in
    the count rather than a wrong number in it.
    """
    if outcome not in PILOT_OUTCOMES:
        logger.warning(
            "pilot_outcome_dropped reason=unknown_outcome",
            extra={"outcome": "dropped"},
        )
        return False
    # Objection ids come from the taxonomy and match methods from a Literal, but
    # both are validated here anyway: this emitter is the one place a caller
    # could otherwise put arbitrary text into a log line.
    safe_id = objection_id if _is_token(objection_id) else "none"
    safe_method = match_method if _is_token(match_method) else "none"
    safe_principal = principal_tag if principal_tag and _is_tag(principal_tag) else "none"
    logger.info(
        "pilot_outcome outcome=%s objection=%s method=%s principal=%s request=%s",
        outcome,
        safe_id,
        safe_method,
        safe_principal,
        request_id or "none",
    )
    return True


def _is_token(value: Any) -> bool:
    """Only short, punctuation-light tokens are written.

    Objection ids are dotted decimals and match methods are lowercase words, so
    this admits the real values and refuses anything carrying spaces, quotes or
    separators that could forge a field boundary in the log line.
    """
    return (
        isinstance(value, str)
        and 0 < len(value) <= 16
        and all(char.isalnum() or char in "._-" for char in value)
    )


def _is_tag(value: str) -> bool:
    return value.startswith("principal:sha256:") and len(value) <= 40
