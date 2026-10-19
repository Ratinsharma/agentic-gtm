"""Summarize internal rehearsal runs without exporting their content.

This is the read side of the workflow instrumentation. `pilot_metrics`
counts every outcome at request time, including refusals that never produce a
stored run. This module answers the complementary question from what *was*
stored: how much correction did the drafts that survived need?

Inputs are the stored payloads (`PilotStore.list_runs` results and
`PilotStore.list_feedback` records — see `index_feedback_by_run` for the flat
feedback shape), never free text selected for reporting. Outputs are counts and
rates only. A summary that quotes objection wording or feedback comments would
turn an analysis artifact into a second copy of the data it was supposed to
reduce.

Run it with `python -m orchestrator.pilot_analysis --ae <email>`.

Scope is deliberately internal rehearsal. These definitions align with
`enablement/certification/pilot-analysis-plan.md`, but that plan governs an
external pilot with named users, consent, and verification rules that do not
exist here. Nothing in this module authorizes external use.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Mapping, Sequence
from typing import Any

from .objection_copilot.schemas import REVIEW_CHECKS


def _readable_run(run: Any) -> dict[str, Any] | None:
    return dict(run) if isinstance(run, Mapping) else None


def _feedback_payload(entry: Any) -> dict[str, Any] | None:
    if not isinstance(entry, Mapping):
        return None
    payload = entry.get("payload", entry)
    return dict(payload) if isinstance(payload, Mapping) else None


def summarize_rehearsal(
    runs: Sequence[Any],
    feedback_by_run: Mapping[str, Sequence[Any]] | None = None,
) -> dict[str, Any]:
    """Summarize correction burden from stored runs and feedback.

    Correction is defined conservatively as *any* of: the category was
    overridden, the router clarified instead of answering, feedback rated the
    draft 2 or lower, feedback marked it not helpful, or feedback reported an
    issue. A run with none of those signals still needed AE time to read and
    check it; this summary does not pretend otherwise, it only separates the
    drafts that demonstrably needed work from the ones that did not.

    Every rate shares one denominator: the number of readable runs. Counts are
    taken over runs, never over run identifiers, so a store that repeats a
    `run_id` or stores a non-string one cannot make two sibling rates disagree.
    """
    if not isinstance(runs, Sequence) or isinstance(runs, (str, bytes)):
        raise ValueError("runs must be a sequence of stored run payloads")
    feedback_map: Mapping[str, Sequence[Any]] = (
        feedback_by_run if feedback_by_run else {}
    )
    if not isinstance(feedback_map, Mapping):
        raise ValueError("feedback_by_run must map run_id to feedback entries")

    readable: list[dict[str, Any]] = []
    unreadable_runs = 0
    for run in runs:
        record = _readable_run(run)
        if record is None:
            unreadable_runs += 1
            continue
        readable.append(record)

    total = len(readable)
    ready = sum(1 for run in readable if run.get("status") == "ready_for_ae_review")
    override = sum(
        1
        for run in readable
        if isinstance(run.get("classification"), Mapping)
        and run["classification"].get("match_method") == "override"
    )
    clarify = sum(
        1
        for run in readable
        if isinstance(run.get("classification"), Mapping)
        and run["classification"].get("match_method") == "clarify"
    )
    checks = [run.get("review_checks") for run in readable]
    checks_completed = sum(
        1
        for record in checks
        if isinstance(record, Mapping)
        and all(record.get(check) is True for check in REVIEW_CHECKS)
    )

    feedback_runs = 0
    feedback_count = 0
    ratings: list[float] = []
    low_ratings = 0
    not_helpful = 0
    issues_reported = 0
    next_step_scheduled = 0
    unreadable_feedback_runs = 0
    unreadable_feedback_entries = 0
    runs_with_feedback = 0
    correction_runs = 0

    for run in readable:
        run_id = run.get("run_id")
        needs_correction = override_match(run) or clarify_match(run)
        # Feedback is keyed by run_id, and a store may store a UUID rather than
        # a string. Both are legitimate keys; neither is a reason to skip the
        # run's own correction signals.
        entries = feedback_map.get(run_id, []) if run_id is not None else []
        if not isinstance(entries, Sequence) or isinstance(entries, (str, bytes)):
            unreadable_feedback_runs += 1
            if needs_correction:
                correction_runs += 1
            continue
        payloads = [_feedback_payload(entry) for entry in entries]
        bad = sum(1 for payload in payloads if payload is None)
        if bad:
            unreadable_feedback_runs += 1
            unreadable_feedback_entries += bad
        valid_payloads = [payload for payload in payloads if payload is not None]
        if valid_payloads:
            runs_with_feedback += 1
            feedback_count += len(valid_payloads)
        for payload in valid_payloads:
            rating = payload.get("rating")
            if isinstance(rating, bool):
                pass
            elif isinstance(rating, (int, float)):
                rating_number = float(rating)
                ratings.append(rating_number)
                if rating_number <= 2:
                    low_ratings += 1
                    needs_correction = True
            if payload.get("helpful") is False:
                not_helpful += 1
                needs_correction = True
            issues = payload.get("issues")
            if isinstance(issues, Sequence) and not isinstance(issues, (str, bytes)) and len(issues) > 0:
                issues_reported += 1
                needs_correction = True
            if payload.get("next_step") == "scheduled":
                next_step_scheduled += 1
        if needs_correction:
            correction_runs += 1
    feedback_runs = runs_with_feedback

    def rate(count: int, denominator: int | None = None) -> float | None:
        base = total if denominator is None else denominator
        return (count / base) if base else None

    return {
        "total_runs": total,
        "unreadable_run_entries": unreadable_runs,
        "unreadable_feedback_runs": unreadable_feedback_runs,
        "unreadable_feedback_entries": unreadable_feedback_entries,
        "ready_for_ae_review": ready,
        "ready_rate": rate(ready),
        "override_count": override,
        "override_rate": rate(override),
        "clarify_count": clarify,
        "clarify_rate": rate(clarify),
        # Review checks are only meaningful for runs that actually reached AE
        # review. Dividing by every run conflated "never entered review" with
        # "entered review and skipped the checks".
        "review_checks_completed": checks_completed,
        "review_checks_completed_rate": rate(checks_completed, ready),
        "review_checks_denominator": ready,
        "feedback_runs": feedback_runs,
        "feedback_count": feedback_count,
        "feedback_coverage": rate(feedback_runs),
        "mean_rating": (sum(ratings) / len(ratings)) if ratings else None,
        "rating_count": len(ratings),
        "low_ratings": low_ratings,
        "not_helpful": not_helpful,
        "issues_reported": issues_reported,
        "next_step_scheduled": next_step_scheduled,
        "correction_runs": correction_runs,
        "correction_rate": rate(correction_runs),
    }


def override_match(run: Mapping[str, Any]) -> bool:
    classification = run.get("classification")
    return (
        isinstance(classification, Mapping)
        and classification.get("match_method") == "override"
    )


def clarify_match(run: Mapping[str, Any]) -> bool:
    classification = run.get("classification")
    return (
        isinstance(classification, Mapping)
        and classification.get("match_method") == "clarify"
    )


def index_feedback_by_run(entries: Sequence[Any]) -> dict[str, list[Any]]:
    """Group a flat `PilotStore.list_feedback` result by `run_id`.

    `list_feedback` returns a flat list of `{feedback_id, run_id, created_at,
    payload}`. `summarize_rehearsal` wants it grouped. Accepting the flat shape
    directly and raising, while the docstring named the flat shape as the
    input, meant an operator following the documentation got a ValueError.
    """
    grouped: dict[str, list[Any]] = {}
    for entry in entries or ():
        if not isinstance(entry, Mapping):
            continue
        run_id = entry.get("run_id")
        if run_id is None:
            continue
        grouped.setdefault(str(run_id), []).append(entry)
    return grouped


async def _summarize_ae(email: str, limit: int) -> dict[str, Any]:
    from .pilot_store import PilotStore

    store = PilotStore()
    runs = await store.list_runs(email, limit=limit)
    feedback = await store.list_feedback(email, limit=limit)
    return summarize_rehearsal(runs, index_feedback_by_run(feedback))


def main(argv: Sequence[str] | None = None) -> int:
    """Print a rehearsal summary as JSON.

        python -m orchestrator.pilot_analysis --ae someone@example.com

    Reads one AE's retained runs and feedback and reports counts and rates
    only. No case text or feedback comment is printed or stored.
    """
    parser = argparse.ArgumentParser(prog="orchestrator.pilot_analysis", description=__doc__)
    parser.add_argument("--ae", required=True, help="AE email identifying the tenant")
    parser.add_argument("--limit", type=int, default=200, help="max runs to read")
    args = parser.parse_args(argv)
    print(json.dumps(asyncio.run(_summarize_ae(args.ae, args.limit)), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
