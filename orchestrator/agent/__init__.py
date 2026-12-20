"""Buyer-facing agent helpers.

Phase 1a ships the injection guard and the run trace. The researcher, writer,
and verifier loop is a later phase. Nothing in this package sends email.
"""

from orchestrator.agent.injection import apply_injection_guard, scan_untrusted, wrap_untrusted
from orchestrator.agent.trace import new_trace, read_trace, validate_trace, write_trace

__all__ = [
    "apply_injection_guard",
    "new_trace",
    "read_trace",
    "scan_untrusted",
    "validate_trace",
    "wrap_untrusted",
    "write_trace",
]
