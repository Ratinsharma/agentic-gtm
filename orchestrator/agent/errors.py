"""Errors the agent loop shows to the operator. None of these send anything."""

from __future__ import annotations


class DraftError(RuntimeError):
    """The run cannot start, or a queue transition is invalid."""


class BudgetError(DraftError):
    """A USD cap stopped the run before another model call."""
