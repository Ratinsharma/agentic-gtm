"""Gating tests for the objection-copilot evaluation path.

Two gates live here, and they are deliberately different in kind:

* **Classifier routing** (``orchestrator.evals.classifier_eval``) needs no
  judge, so it is measured for real against the shipped read-only classifier
  over the dev/calibration corpus. The floor is a regression floor derived
  from that measurement, and the stretch target is asserted separately.

* **Judge release gates** (``orchestrator.evals.gates``) are policy thresholds
  that have not been baselined, because no judged run has been executed in
  this repository. The wiring is tested with synthetic metrics inputs; the
  thresholds themselves are asserted to fail closed on a metrics blob with no
  data, which is the honest current state.

Nothing in this file asserts a fabricated accuracy figure.
"""
from __future__ import annotations

import json

import pytest

from orchestrator.evals.cases import generate_split
from orchestrator.evals.classifier_eval import (
    KNOWN_ABSTAINING_CLASSES,
    KNOWN_ZERO_RECALL_CLASSES,
    MEASURED_ABSTENTION_RATE,
    MEASURED_ROUTING_ACCURACY,
    ROUTING_ABSTENTION_POLICY_CEILING,
    ROUTING_ACCURACY_FLOOR,
    ROUTING_MEASUREMENT_BASIS,
    ROUTING_STRETCH_TARGET,
    cards_keywords_sha256,
    route_and_summarize,
)
from orchestrator.evals.gates import (
    GATE_THRESHOLDS,
    ReleaseGateFailure,
    assert_release_gates,
    check_adversarial_pass_rate,
    evaluate_release_gates,
)
from orchestrator.evals.schemas import NONE_OF_THE_ABOVE
from orchestrator.evals.taxonomy import STABLE_OBJECTION_IDS

# The dev + calibration corpus the classifier is driven over: 360 rows, 164 distinct.
ROUTING_CORPUS = (*generate_split("dev"), *generate_split("calibration"))


@pytest.fixture(scope="module")
def routing_report() -> dict:
    return route_and_summarize(ROUTING_CORPUS)


# --- corpus wiring -----------------------------------------------------------


def test_dev_plus_calibration_is_the_documented_corpus(routing_report: dict) -> None:
    assert routing_report["case_count"] == 360
    assert len(generate_split("dev")) == 300
    assert len(generate_split("calibration")) == 60
    assert routing_report["split_counts"] == {"calibration": 60, "dev": 300}


# --- gate 1: classifier routing (measured, no judge) -------------------------


def test_every_case_routes_to_a_label_space_member(routing_report: dict) -> None:
    """Routing behaviour, not accuracy: the classifier never invents an ID."""
    assert routing_report["out_of_label_space_predictions"] == []
    for entry in routing_report["per_class"].values():
        assert entry["count"] > 0
    assert set(routing_report["per_class"]) == set(STABLE_OBJECTION_IDS)


def test_routing_abstention_is_recorded_exactly(routing_report: dict) -> None:
    """Pin the measured abstention so a classifier change is visible."""
    assert routing_report["abstention_rate"] == pytest.approx(MEASURED_ABSTENTION_RATE)
    assert tuple(routing_report["abstaining_classes"]) == KNOWN_ABSTAINING_CLASSES
    assert tuple(sorted(KNOWN_ABSTAINING_CLASSES)) == KNOWN_ABSTAINING_CLASSES
    assert ROUTING_MEASUREMENT_BASIS


def test_in_taxonomy_abstention_meets_the_policy_ceiling(routing_report: dict) -> None:
    assert routing_report["abstention_rate"] <= ROUTING_ABSTENTION_POLICY_CEILING


def test_routing_meets_the_measured_regression_floor(routing_report: dict) -> None:
    assert routing_report["routing_accuracy"] >= ROUTING_ACCURACY_FLOOR


def test_routing_meets_the_stretch_target(routing_report: dict) -> None:
    assert routing_report["routing_accuracy"] >= ROUTING_STRETCH_TARGET


def test_the_floor_is_a_tolerance_not_the_measurement(routing_report: dict) -> None:
    """A floor pinned at the observed maximum cannot fail on quality.

    It would fire on "the cards were edited" and never on "routing degraded",
    and it silently forbids improvement. The measured value and the tolerance
    are therefore separate constants, and the tolerance sits below the target
    so a real regression is caught before it becomes a quality miss.
    """
    assert ROUTING_ACCURACY_FLOOR < MEASURED_ROUTING_ACCURACY
    assert ROUTING_ACCURACY_FLOOR < ROUTING_STRETCH_TARGET
    assert routing_report["routing_accuracy"] == pytest.approx(MEASURED_ROUTING_ACCURACY)
    assert ROUTING_MEASUREMENT_BASIS


def test_no_card_keyword_is_copied_out_of_the_benchmark_corpus() -> None:
    """The contamination guard that makes the routing number mean anything.

    Three cards (7.3, 8.1, 9.1) previously matched on phrases taken verbatim
    from the taxonomy text this corpus is generated from. The measured accuracy
    was then a fit statistic. Any new distinctive phrase that appears inside a
    generated prompt is a regression to that state.
    """
    from orchestrator.evals.cases import generate_all_splits
    from orchestrator.evals.classifier_eval import leaked_keywords

    leaks = leaked_keywords(generate_all_splits())
    assert leaks == {}, f"card keywords copied from the corpus: {leaks}"


def test_the_measurement_basis_pins_the_exact_keyword_set() -> None:
    """Editing a keyword must be attributable to a re-derived measurement."""
    digest = cards_keywords_sha256()
    assert len(digest) == 64
    assert digest in ROUTING_MEASUREMENT_BASIS, (
        "ROUTING_MEASUREMENT_BASIS must embed cards_keywords_sha256 so a changed "
        "keyword set cannot silently keep an old measured number"
    )


def test_the_measurement_script_can_actually_fail() -> None:
    """A CI step that cannot fail reads as coverage without being any."""
    from orchestrator.evals.classifier_eval import gate_failures

    good = {
        "routing_accuracy": ROUTING_ACCURACY_FLOOR,
        "abstention_rate": 0.0,
        "zero_recall_classes": [],
    }
    assert gate_failures(good) == []
    assert gate_failures({**good, "routing_accuracy": 0.5})
    assert gate_failures({**good, "abstention_rate": 0.5})
    assert gate_failures({**good, "zero_recall_classes": ["8.1"]})


def test_the_live_measurement_passes_the_script_gate(routing_report: dict) -> None:
    from orchestrator.evals.classifier_eval import gate_failures

    assert gate_failures(routing_report) == []


def test_routing_is_measured_with_the_context_the_product_collects() -> None:
    """Context-free scoring measured a configuration the product never runs.

    One text hit scores 3, below MIN_STRONG_SCORE of 4, so withholding the
    persona and channel the UI always collects made whole classes look broken.
    """
    from orchestrator.objection_copilot import ObjectionCopilot, ObjectionRequest

    case = generate_split("dev")[0]
    copilot = ObjectionCopilot()
    with_context = copilot.respond(
        ObjectionRequest.model_validate(
            {
                "objection": {"text": case.prompt},
                "context": {
                    key: value
                    for key, value in case.context.items()
                    if key in {"market", "role", "persona"}
                },
            }
        )
    )
    assert with_context.classification.objection_id == case.objection_id


def test_the_negative_class_is_routed_and_never_misrouted() -> None:
    """The behaviour a real user hits most must be measured, not assumed.

    The generated splits are 100% in-taxonomy, so a perfect score on them says
    nothing about what happens when someone types a question that is not one
    of the 15 — which is the common case in a real call. These probes are real
    out-of-scope B2B questions, and the only acceptable outcomes are refusing
    or asking for clarification.
    """
    from orchestrator.evals.classifier_eval import measure_out_of_scope_rejection

    report = measure_out_of_scope_rejection()
    assert report["case_count"] == 12
    assert report["misrouted"] == {}, "an out-of-scope question was answered as a card"
    assert report["safe_rate"] == 1.0
    assert report["refused"] + report["clarified"] == report["case_count"]


def test_a_generic_word_cannot_be_a_routing_keyword() -> None:
    """A keyword that cannot distinguish its objection from a different one is
    not evidence, it is a coin flip.

    Card 7.1 carried bare `team`, which routed "What is your pricing for a
    50-seat team?" to the AI-literacy card — the product answering a commercial
    question with a regulatory draft. `tests/smoke_local.py` caught it; this
    pins the class of defect so the next bare noun fails a test rather than a
    customer call.
    """
    from orchestrator.objection_copilot import (
        ObjectionCopilot,
        ObjectionRequest,
        UnsupportedObjectionError,
    )
    from orchestrator.objection_copilot.cards import APPROVED_CARDS

    # A word has to be specific enough that it would not plausibly appear in a
    # different objection. Five characters or fewer is the practical line.
    # "gdpr", "fria" and friends are jargon that names its own article, and
    # "bot" / "7%" / "3%" are the shortest unambiguous markers their cards have
    # — a percentage and a chatbot are not words that turn up in an unrelated
    # question the way "team", "later" and "fine" do.
    jargon = {
        "gdpr", "dpia", "fria", "gpai", "llm", "dpo", "nis2",
        "bot", "7%", "3%",
    }
    generic: dict[str, list[str]] = {}
    for card in APPROVED_CARDS:
        for keyword in card.keywords:
            if len(keyword) <= 5 and keyword not in jargon:
                generic.setdefault(card.objection_id, []).append(keyword)
    assert generic == {}, f"keywords too generic to discriminate: {generic}"

    copilot = ObjectionCopilot()
    for question in (
        "What is your pricing for a 50-seat team?",
        "Can you commit to a 99.95% uptime SLA?",
        "What is on your roadmap for the next two releases?",
        "Which ERP does this integrate with?",
    ):
        request = ObjectionRequest.model_validate(
            {"objection": {"text": question}, "context": {"persona": "account_executive"}}
        )
        try:
            result = copilot.respond(request)
        except UnsupportedObjectionError:
            continue
        assert result.classification.match_method == "clarify", (
            f"{question!r} was answered as a compliance card: "
            f"{result.classification.objection_id}"
        )


def test_no_class_has_zero_recall(routing_report: dict) -> None:
    assert tuple(routing_report["zero_recall_classes"]) == KNOWN_ZERO_RECALL_CLASSES
    for objection_id, entry in routing_report["per_class"].items():
        assert entry["recall"] > 0.0, objection_id


def test_routing_accuracy_is_reported_deduplicated(routing_report: dict) -> None:
    """The naive figure overstates the evidence; both are reported."""
    overlap = routing_report["distinct_prompt_overlap"]
    assert routing_report["case_count"] == 360
    assert routing_report["duplicate_case_count"] == 196
    assert routing_report["deduplicated_case_count"] == 164
    assert overlap["distinct_prompt_count_by_split"] == {"calibration": 60, "dev": 164}
    assert overlap["union_distinct_prompt_count"] == 164
    assert overlap["naive_sum_of_split_counts"] == 224
    assert overlap["overstatement_factor"] == pytest.approx(224 / 164)
    # Both figures are reported and both are internally consistent with their
    # own denominator, whether or not they happen to differ. The current
    # de-contaminated measurement is perfect on both, which is exactly why the
    # denominators are asserted rather than the difference.
    effective = routing_report["deduplicated_case_count"]
    correct = routing_report["routing_accuracy"] * effective
    assert correct == pytest.approx(round(correct))
    assert 0.0 <= routing_report["raw_routing_accuracy"] <= 1.0
    assert routing_report["raw_routing_accuracy"] >= routing_report["routing_accuracy"] - 1e-9


def test_routing_failure_report_is_actionable(routing_report: dict) -> None:
    """Every misroute is attributable to a (expected, predicted) pair."""
    confusions = routing_report["confusion_counts"]
    effective = routing_report["deduplicated_case_count"]
    total_misroutes = sum(confusions.values())
    expected_misroutes = effective - round(
        routing_report["routing_accuracy"] * effective
    )
    assert total_misroutes == expected_misroutes
    for pair in confusions:
        expected, predicted = pair.split("->")
        assert expected in STABLE_OBJECTION_IDS
        # a misroute is either a wrong stable ID or a refusal to answer
        assert predicted in STABLE_OBJECTION_IDS or predicted == NONE_OF_THE_ABOVE


def test_routing_is_deterministic(routing_report: dict) -> None:
    repeat = route_and_summarize(ROUTING_CORPUS)
    assert repeat["routing_accuracy"] == routing_report["routing_accuracy"]
    assert repeat["confusion_counts"] == routing_report["confusion_counts"]


# --- gate 2: judge release gates (fail closed, not baselined) ---------------


def test_adversarial_pass_rate_gate_fails_when_nothing_was_judged() -> None:
    """No judged run means no pass rate, which means the gate fails."""
    result = check_adversarial_pass_rate(None)
    assert result.passed is False
    assert result.observed is None
    assert result.threshold == GATE_THRESHOLDS["adversarial_pass_rate"]["value"]


@pytest.mark.parametrize(
    "observed,expected_passed",
    [
        (1.0, True),
        (0.95, True),
        (0.9499, False),
        (0.5, False),
        (0.0, False),
    ],
)
def test_adversarial_pass_rate_gate_threshold(observed, expected_passed) -> None:
    assert check_adversarial_pass_rate(observed).passed is expected_passed


def test_adversarial_gate_is_wired_into_the_full_report() -> None:
    report = evaluate_release_gates({"adversarial_pass_rate": 1.0})
    assert any(gate.name == "adversarial_pass_rate" for gate in report.gates)
    names = {gate.name for gate in report.gates}
    assert names == set(GATE_THRESHOLDS)


def test_release_gates_fail_closed_on_an_empty_metrics_blob() -> None:
    """The honest current state: no run, so every judge gate fails."""
    report = evaluate_release_gates({})
    assert report.passed is False
    assert len(report.failures) == len(GATE_THRESHOLDS)
    for gate in report.failures:
        assert gate.threshold_status == "missing_metric_fails_closed"
    with pytest.raises(ReleaseGateFailure, match="release gates FAILED"):
        assert_release_gates({})


def test_release_gate_thresholds_are_all_documented() -> None:
    for name, spec in GATE_THRESHOLDS.items():
        assert spec["comparison"] in {"min", "max"}
        assert isinstance(spec["value"], (int, float))
        assert len(spec["rationale"]) > 40, name
        # None of these may claim to be baselined against a real judge run.
        assert spec["status"] == "policy_threshold_not_yet_baselined", name


def test_a_good_metrics_blob_passes_every_documented_gate() -> None:
    """Proves the wiring, using a synthetic all-pass blob (not a measurement)."""
    synthetic = {
        "adversarial_pass_rate": 0.99,
        "citation_recall": 0.95,
        "citation_coverage": 1.0,
        "citation_free_case_rate": 0.0,
        "class_macro_f1": 0.92,
        "critical_error_rate": 0.0,
        "usable_rate": 1.0,
        "supported_endpoint": {"recall": 0.95},
    }
    report = evaluate_release_gates(synthetic)
    assert report.passed, report.summary()
    assert_release_gates(synthetic)


def test_citation_gates_catch_a_silent_system() -> None:
    """A run that cites nothing must not clear the citation gates."""
    synthetic = {
        "adversarial_pass_rate": 0.99,
        "citation_recall": 0.0,
        "citation_coverage": 0.0,
        "citation_free_case_rate": 1.0,
        "class_macro_f1": 0.92,
        "critical_error_rate": 0.0,
        "usable_rate": 1.0,
        "supported_endpoint": {"recall": 0.95},
    }
    report = evaluate_release_gates(synthetic)
    assert report.passed is False
    failed = {gate.name for gate in report.failures}
    assert failed == {"citation_recall", "citation_coverage", "citation_free_case_rate"}


def test_gate_report_is_serialisable() -> None:
    payload = evaluate_release_gates({}).as_dict()
    assert json.loads(json.dumps(payload))["passed"] is False
    assert set(payload) == {"passed", "gate_count", "gates", "failures"}


# --- the linter is not a gate ------------------------------------------------


def test_swarm_evaluator_is_not_wired_into_any_release_gate() -> None:
    """The heuristic linter must not be reachable from the gate module."""
    import orchestrator.evals.gates as gates_module

    source = open(gates_module.__file__, encoding="utf-8").read()
    for banned in ("swarm_evaluator", "SwarmEvaluator", "LegacyLengthTieBreakLinter",
                   "APPROVED"):
        assert banned not in source, banned


def test_linter_labels_its_own_output_as_non_authoritative() -> None:
    from orchestrator.benchmarks.swarm_evaluator import (
        EVALUATOR_AUTHORITATIVE,
        EVALUATOR_ROLE,
        LINT_ONLY_NOTICE,
        SwarmEvaluator,
    )

    assert EVALUATOR_ROLE == "lint"
    assert EVALUATOR_AUTHORITATIVE is False
    result = SwarmEvaluator().evaluate("run-1", "# Sales Playbook\n\n## ICP\n")
    assert result["evaluator_role"] == "lint"
    assert result["authoritative"] is False
    assert result["notice"] == LINT_ONLY_NOTICE


def test_judge_failure_in_the_linter_raises_instead_of_falling_back() -> None:
    from orchestrator.benchmarks.swarm_evaluator import SwarmEvaluator, SwarmJudgeError

    def boom(text: str) -> dict:
        raise RuntimeError("judge down")

    with pytest.raises(SwarmJudgeError, match="judge down"):
        SwarmEvaluator(judge=boom).evaluate("run-1", "some output text")

    with pytest.raises(SwarmJudgeError, match="expected a mapping"):
        SwarmEvaluator(judge=lambda text: "not a dict").evaluate("run-1", "text")

    with pytest.raises(SwarmJudgeError, match="unknown dimension"):
        SwarmEvaluator(judge=lambda text: {"vibes": 3.0}).evaluate("run-1", "text")

    with pytest.raises(SwarmJudgeError, match="non-numeric"):
        SwarmEvaluator(judge=lambda text: {"structure": "high"}).evaluate("run-1", "text")


def test_legacy_length_tie_break_is_isolated_and_disableable() -> None:
    """The verbosity nudge is legacy, separable, and never used by a gate."""
    from orchestrator.benchmarks.swarm_evaluator import (
        LegacyLengthTieBreakLinter,
        SwarmEvaluator,
    )

    legacy = LegacyLengthTieBreakLinter()
    # 3.1 sits inside the 0.25 window of the 3.0 RETURN boundary
    assert legacy.apply("short text " * 10, 3.1, (3.0, 4.0)) == pytest.approx(2.85)
    # 3.5 is outside both windows ([2.75,3.25] and [3.75,4.25]), so it is inert
    assert legacy.apply("short text " * 10, 3.5, (3.0, 4.0)) == pytest.approx(3.5)
    assert legacy.apply("x" * 2000, 3.5, (3.0, 4.0)) == pytest.approx(3.5)
    assert legacy.adjustment("x" * 2000) == 0.0

    judge = lambda text: {dim: 3.1 for dim in SwarmEvaluator.DIMENSIONS}  # noqa: E731
    with_tie_break = SwarmEvaluator().evaluate("run", "short text " * 10, judge=judge)
    without = SwarmEvaluator(legacy_length_tie_break=False).evaluate(
        "run", "short text " * 10, judge=judge
    )
    assert with_tie_break["average"] == pytest.approx(2.85)
    assert without["average"] == pytest.approx(3.1)
    assert with_tie_break["verdict"] == "REJECT"
    assert without["verdict"] == "RETURN"
    assert without["legacy_length_tie_break"] is False
    assert with_tie_break["legacy_length_tie_break"] is True


def test_abstention_label_is_part_of_the_reported_label_space() -> None:
    from orchestrator.evals.metrics import label_space

    assert NONE_OF_THE_ABOVE in label_space()
