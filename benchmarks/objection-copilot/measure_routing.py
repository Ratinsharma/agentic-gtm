"""Re-derive the classifier routing measurement that the gate floors encode.

    python benchmarks/objection-copilot/measure_routing.py
    python benchmarks/objection-copilot/measure_routing.py --json

Drives the shipped classifier read-only over the deduplicated dev + calibration
corpus (300 dev + 60 calibration cases, 164 distinct after deduplication) and
prints the deduplicated routing accuracy, abstention rate, per-class recall, and
the confusion pairs.

Use this whenever classifier routing changes, then update the constants in
``orchestrator/evals/classifier_eval.py`` deliberately: raising
``ROUTING_ACCURACY_FLOOR`` to a new measurement is fine, lowering it to make a
red build green is not.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from orchestrator.evals.calibration import (  # noqa: E402
    MIN_INTER_RATER_KAPPA,
    RATERS_PER_CASE,
)
from orchestrator.evals.cases import generate_split  # noqa: E402
from orchestrator.evals.classifier_eval import (  # noqa: E402  # noqa: E402
    ROUTING_ABSTENTION_POLICY_CEILING,
    ROUTING_ACCURACY_FLOOR,
    ROUTING_MEASUREMENT_BASIS,
    ROUTING_STRETCH_TARGET,
    measure_out_of_scope_rejection,
    route_and_summarize,
)
from orchestrator.evals.classifier_eval import (  # noqa: E402
    gate_failures as classifier_gate_failures,
)

SPLITS = ("dev", "calibration")


def gate_failures(report: dict) -> list[str]:
    """Reasons the current measurement must not be accepted.

    Delegates to the library so this script and the test suite assert exactly
    the same conditions; a CI step that cannot fail is a step that reads as
    coverage without providing any.
    """
    return classifier_gate_failures(report)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON only")
    parser.add_argument(
        "--no-gate",
        action="store_true",
        help="report the measurement without failing on a gate breach",
    )
    args = parser.parse_args()

    corpus = [case for split in SPLITS for case in generate_split(split)]
    report = route_and_summarize(corpus)
    failures = gate_failures(report)

    if args.json:
        print(json.dumps({**report, "gate_failures": failures}, indent=2, sort_keys=True))
        return 1 if failures and not args.no_gate else 0

    print(f"basis: {ROUTING_MEASUREMENT_BASIS}")
    print(f"splits: {', '.join(SPLITS)}")
    print(
        f"rows={report['case_count']} deduplicated={report['deduplicated_case_count']} "
        f"duplicates={report['duplicate_case_count']}"
    )
    print(
        f"routing_accuracy={report['routing_accuracy']:.8f} "
        f"(floor {ROUTING_ACCURACY_FLOOR}, target {ROUTING_STRETCH_TARGET})"
    )
    print(f"raw_routing_accuracy={report['raw_routing_accuracy']:.8f}")
    print(
        f"abstention_rate={report['abstention_rate']:.8f} "
        f"(policy ceiling {ROUTING_ABSTENTION_POLICY_CEILING})"
    )
    print(f"match_methods={report['match_methods']}")
    print(f"zero_recall_classes={report['zero_recall_classes']}")
    print(f"abstaining_classes={report['abstaining_classes']}")
    print("per_class:")
    for objection_id, stats in report["per_class"].items():
        confusions = stats["top_confusions"]
        suffix = f"  confusions={confusions}" if confusions else ""
        print(
            f"  {objection_id}: {stats['correct']}/{stats['count']} "
            f"recall={stats['recall']:.4f}{suffix}"
        )
    print("confusion_counts:")
    for pair, count in report["confusion_counts"].items():
        print(f"  {pair}: {count}")
    overlap = report["distinct_prompt_overlap"]
    print(
        "prompt_overlap: "
        f"union_distinct={overlap['union_distinct_prompt_count']} "
        f"naive_sum={overlap['naive_sum_of_split_counts']} "
        f"overstatement={overlap['overstatement_factor']}x"
    )
    print(
        f"human_calibration: {RATERS_PER_CASE} raters/case, "
        f"required kappa >= {MIN_INTER_RATER_KAPPA}, 0 labels collected"
    )
    negative = measure_out_of_scope_rejection()
    print(
        "out_of_scope: "
        f"n={negative['case_count']} refused={negative['refused']} "
        f"clarified={negative['clarified']} "
        f"misrouted={len(negative['misrouted'])} "
        f"safe_rate={negative['safe_rate']:.4f}"
    )
    if failures:
        print("")
        for failure in failures:
            print(f"GATE FAILURE: {failure}")
        if args.no_gate:
            return 0
        return 1
    print("gates: routing accuracy at or above floor, abstention within ceiling")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
