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
from collections.abc import Sequence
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
from orchestrator.evals.internal_bank import (  # noqa: E402
    InternalBankError,
    InternalBankNotCollected,
    evaluate_internal_bank,
    load_internal_bank,
    summarize_internal_bank,
)

SPLITS = ("dev", "calibration")

#: Minimum held-out bank size before a rate means anything. A one-case bank
#: reporting `accuracy: 1.0` reads exactly like a passing bank.
INTERNAL_BANK_MIN_CASES = 30

#: Minimum acceptable accuracy and safe rate on real AE wording. The synthetic
#: corpus is generated from the repo's own taxonomy sentences and scores far
#: above this; the held-out bank exists precisely because that number does not
#: transfer, so holding it to the synthetic threshold would be meaningless.
INTERNAL_BANK_MIN_RATE = 0.85


def gate_failures(report: dict) -> list[str]:
    """Reasons the current measurement must not be accepted.

    Delegates to the library so this script and the test suite assert exactly
    the same conditions; a CI step that cannot fail is a step that reads as
    coverage without providing any.
    """
    return classifier_gate_failures(report)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON only")
    parser.add_argument(
        "--no-gate",
        action="store_true",
        help="report the measurement without failing on a gate breach",
    )
    parser.add_argument(
        "--internal-bank",
        type=Path,
        default=None,
        help=(
            "evaluate a validated internal redacted bank alongside the synthetic "
            "corpus; reported separately and never used for tuning"
        ),
    )
    args = parser.parse_args(argv)

    corpus = [case for split in SPLITS for case in generate_split(split)]
    report = route_and_summarize(corpus)
    corpus_failures = gate_failures(report)
    internal_bank = None
    internal_bank_failed = False
    if args.internal_bank is not None:
        try:
            bank = load_internal_bank(args.internal_bank)
            internal_bank = {
                "summary": summarize_internal_bank(bank),
                "evaluation": evaluate_internal_bank(bank),
            }
        except InternalBankNotCollected as error:
            # The template ships empty on purpose. Pointing the harness at it
            # is a status, not a crash and not an incident.
            internal_bank = {"status": "not_collected", "error": str(error)}
        except InternalBankError as error:
            # Everything else that fails here is an incident: a bank that was
            # rejected for a redaction or retention violation. Reporting it as
            # `not_collected` would tell the pilot lead to go and collect more
            # cases when the real problem is that their file leaks an email.
            internal_bank_failed = True
            internal_bank = {"status": "rejected", "error": str(error)}

    # A held-out bank that scored badly is a gate failure, not a footnote. The
    # synthetic corpus measures the router against its own sentences; this is
    # the only instrument that can say it does not generalize.
    bank_gate_failures: list[str] = []
    if "evaluation" in (internal_bank or {}):
        evaluation = internal_bank["evaluation"]
        if evaluation["case_count"] < INTERNAL_BANK_MIN_CASES:
            bank_gate_failures.append(
                f"internal bank has {evaluation['case_count']} cases; "
                f"below the minimum of {INTERNAL_BANK_MIN_CASES}"
            )
        for label, observed in (
            ("accuracy", evaluation["accuracy"]),
            ("safe_rate", evaluation["safe_rate"]),
        ):
            if observed < INTERNAL_BANK_MIN_RATE:
                bank_gate_failures.append(
                    f"internal bank {label} {observed:.4f} is below the minimum "
                    f"{INTERNAL_BANK_MIN_RATE:.2f}"
                )
    if internal_bank_failed:
        bank_gate_failures.append("internal bank was rejected; see internal_bank.error")

    all_gate_failures = corpus_failures + bank_gate_failures

    if args.json:
        payload = {**report, "gate_failures": all_gate_failures}
        if internal_bank is not None:
            payload["internal_bank"] = internal_bank
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 1 if all_gate_failures and not args.no_gate else 0

    print(f"basis: {ROUTING_MEASUREMENT_BASIS}")
    print(f"splits: {', '.join(SPLITS)} (synthetic canonical frames — a regression gate, not a generalization claim)")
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
    if internal_bank is not None:
        if "evaluation" in internal_bank:
            evaluation = internal_bank["evaluation"]
            print(
                "internal_bank: "
                f"n={evaluation['case_count']} correct={evaluation['correct']} "
                f"accuracy={evaluation['accuracy']:.4f} safe_rate={evaluation['safe_rate']:.4f} "
                f"refused={evaluation['refused']} clarified={evaluation['clarified']} "
                f"misrouted={len(evaluation['misrouted'])} "
                f"unsafe_abstentions={evaluation['unsafe_abstention_count']} "
                f"unsafe={evaluation['unsafe_abstentions']}"
            )
            if evaluation["confusion_counts"]:
                print(f"internal_bank confusion: {evaluation['confusion_counts']}")
        else:
            print(f"internal_bank: {internal_bank.get('status')} ({internal_bank.get('error')})")
    if all_gate_failures:
        print("")
        for failure in all_gate_failures:
            print(f"GATE FAILURE: {failure}")
        if args.no_gate:
            return 0
        return 1
    print(
        "gates: routing accuracy at or above floor, abstention within ceiling "
        "(passing proves stability on the corpus's own canonical sentences; "
        "it does not measure real AE wording — see internal_bank)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
