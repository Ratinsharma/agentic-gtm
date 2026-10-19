"""Tests for internal rehearsal summaries.

The inputs are stored payload shapes, not fixtures claiming to be customer
evidence. The point is that correction burden can be computed from counts and
rates without quoting objection wording or feedback comments.
"""
from __future__ import annotations

import json

import pytest

from orchestrator.objection_copilot.schemas import REVIEW_CHECKS
from orchestrator.pilot_analysis import (
    index_feedback_by_run,
    main,
    summarize_rehearsal,
)


def _run(run_id, status, match_method, checks):
    return {
        "run_id": run_id,
        "status": status,
        "classification": {"objection_id": "1.1", "match_method": match_method},
        "review_checks": checks,
    }


def test_rehearsal_summary_counts_correction_without_quoting_content():
    runs = [
        _run(
            "run-ready",
            "ready_for_ae_review",
            "keywords",
            {
                "de-identified": True,
                "source-checked": True,
                "no-conclusion": True,
                "recipient-confirmed": True,
            },
        ),
        _run(
            "run-clarify",
            "needs_human_review",
            "clarify",
            {"de-identified": True, "source-checked": False},
        ),
        _run("run-override", "ready_for_ae_review", "override", {}),
    ]
    feedback = {
        "run-ready": [
            {
                "rating": 5,
                "helpful": True,
                "issues": [],
                "next_step": "scheduled",
                "comment": "This comment must never appear in a summary.",
            }
        ],
        "run-clarify": [
            {
                "rating": 2,
                "helpful": False,
                "issues": ["too generic"],
                "next_step": "unknown",
                "comment": "Neither must this one.",
            }
        ],
    }
    summary = summarize_rehearsal(runs, feedback)
    assert summary["total_runs"] == 3
    assert summary["ready_for_ae_review"] == 2
    assert summary["override_count"] == 1
    assert summary["clarify_count"] == 1
    assert summary["review_checks_completed"] == 1
    assert summary["feedback_runs"] == 2
    assert summary["feedback_count"] == 2
    assert summary["mean_rating"] == pytest.approx(3.5)
    assert summary["low_ratings"] == 1
    assert summary["not_helpful"] == 1
    assert summary["issues_reported"] == 1
    assert summary["next_step_scheduled"] == 1
    assert summary["correction_runs"] == 2
    assert summary["correction_rate"] == pytest.approx(2 / 3)
    blob = json.dumps(summary)
    assert "comment" not in blob
    assert "too generic" not in blob


def test_empty_rehearsal_is_a_status_not_a_score():
    summary = summarize_rehearsal([], {})
    assert summary["total_runs"] == 0
    assert summary["ready_rate"] is None
    assert summary["correction_rate"] is None
    assert summary["mean_rating"] is None


def test_malformed_inputs_are_rejected_not_averaged():
    with pytest.raises(ValueError):
        summarize_rehearsal("not-a-sequence", {})
    with pytest.raises(ValueError):
        summarize_rehearsal([], ["not-a-mapping"])


# --- One denominator for every rate ---------------------------------------


def test_a_repeated_run_id_cannot_make_two_rates_disagree():
    """Three runs sharing an ID are still three runs.

    `clarify_count` counted runs while `correction_runs` counted distinct
    run-id strings, so both were divided by the same denominator and reported
    1.0 and 0.333 for the same data.
    """
    runs = [
        _run("same", "ready_for_ae_review", "clarify", {}) for _ in range(3)
    ]
    summary = summarize_rehearsal(runs, {})
    assert summary["total_runs"] == 3
    assert summary["clarify_count"] == 3
    assert summary["clarify_rate"] == 1.0
    assert summary["correction_runs"] == 3
    assert summary["correction_rate"] == 1.0


def test_a_non_string_run_id_is_not_silently_dropped():
    """`pilot_store.save_run` accepts a UUID; the summary must still count it."""
    import uuid

    run = _run("x", "ready_for_ae_review", "override", {})
    run["run_id"] = uuid.uuid4()
    summary = summarize_rehearsal([run], {})
    assert summary["override_count"] == 1
    assert summary["correction_runs"] == 1
    assert summary["correction_rate"] == 1.0


def test_review_checks_are_measured_against_runs_that_reached_review():
    """A run that never entered AE review cannot fail its review checks."""
    runs = [
        # ready, all checks complete
        _run("a", "ready_for_ae_review", "keywords", dict.fromkeys(REVIEW_CHECKS, True)),
        # ready, checks incomplete
        _run("b", "ready_for_ae_review", "keywords", {}),
        # never ready for review
        _run("c", "needs_human_review", "clarify", {}),
    ]
    summary = summarize_rehearsal(runs, {})
    assert summary["ready_for_ae_review"] == 2
    assert summary["review_checks_completed"] == 1
    assert summary["review_checks_denominator"] == 2
    assert summary["review_checks_completed_rate"] == pytest.approx(0.5)


def test_unreadable_feedback_is_counted_per_entry_not_per_run():
    runs = [_run("a", "ready_for_ae_review", "keywords", {})]
    summary = summarize_rehearsal(runs, {"a": ["not-a-mapping", 7, None]})
    assert summary["unreadable_feedback_runs"] == 1
    assert summary["unreadable_feedback_entries"] == 3


def test_the_real_list_feedback_shape_is_grouped_for_the_caller():
    """`PilotStore.list_feedback` returns a flat list, not a mapping.

    The docstring named that shape as the input while the signature demanded a
    mapping, so an operator following the documentation got a ValueError.
    """
    flat = [
        {"feedback_id": "f1", "run_id": "a", "created_at": "t", "payload": {"rating": 5}},
        {"feedback_id": "f2", "run_id": "b", "created_at": "t", "payload": {"rating": 1}},
        {"feedback_id": "f3", "run_id": "a", "created_at": "t", "payload": {"rating": 4}},
    ]
    grouped = index_feedback_by_run(flat)
    assert set(grouped) == {"a", "b"}
    assert len(grouped["a"]) == 2
    runs = [
        _run("a", "ready_for_ae_review", "keywords", dict.fromkeys(REVIEW_CHECKS, True)),
        _run("b", "ready_for_ae_review", "keywords", dict.fromkeys(REVIEW_CHECKS, True)),
    ]
    summary = summarize_rehearsal(runs, grouped)
    assert summary["feedback_runs"] == 2
    assert summary["feedback_count"] == 3
    assert summary["feedback_coverage"] == 1.0
    assert summary["rating_count"] == 3
    assert summary["low_ratings"] == 1


def test_the_module_has_a_runnable_entry_point():
    """The plan names this module as the rehearsal instrument."""
    assert callable(main)
    with pytest.raises(SystemExit):
        main(["--help"])
