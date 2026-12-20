"""Buyer-facing agent helpers.

The researcher, writer, and verifier loop lives in ``loop.py``. The offline
runtime is the default. Nothing in this package sends email.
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
