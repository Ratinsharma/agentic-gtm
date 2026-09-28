"""Scoring for the held-out objection-copilot evaluation suite.

Two boundaries are load-bearing here.

**The judge boundary.** :func:`run_held_out_judge` hands the judge a
:class:`~orchestrator.evals.schemas.JudgePublicCase` and nothing else. Gold
labels, expected claims, and expected citations never enter the request; they
are reconstructed afterwards, by :func:`golds_for`, and only for scoring. A
judge that raises, returns the wrong case, or returns a malformed verdict
fails the run: there is no heuristic fallback and no silent substitution.

**The deduplication boundary.** The generator emits variants that reuse
persona/channel/frame combinations, so prompts repeat. Rates and percentiles
are computed over deduplicated cases; the raw count is reported alongside so
the size of the effect is never hidden.
"""
from __future__ import annotations

import hashlib
from typing import Any, Mapping, Protocol, Sequence

from .rubric import build_rubric
from .schemas import (
    NONE_OF_THE_ABOVE,
    EvalCase,
    EvalResponse,
    JudgeGold,
    JudgeRequest,
    JudgeVerdict,
    assert_no_label_leakage,
)
from .taxonomy import STABLE_OBJECTION_IDS


class JudgeExecutionError(RuntimeError):
    """Raised when the judge fails, is inconsistent, or is unusable.

    The judge path is fail-closed by design: an evaluation run that cannot be
    scored must fail loudly rather than degrade into a heuristic estimate.
    """


class JudgeCallable(Protocol):
    def __call__(
        self, request: JudgeRequest
    ) -> JudgeVerdict | Mapping[str, Any]: ...


def label_space() -> tuple[str, ...]:
    """Full prediction space, including the abstention sentinel."""
    return (*STABLE_OBJECTION_IDS, NONE_OF_THE_ABOVE)


def golds_for(cases: Sequence[EvalCase]) -> dict[str, JudgeGold]:
    """Reconstruct the answer key. Scoring side only, after the judge ran."""
    return {case.case_id: case.gold() for case in cases}


def run_held_out_judge(
    cases: Sequence[EvalCase],
    responses: Sequence[EvalResponse],
    judge: JudgeCallable,
) -> tuple[JudgeVerdict, ...]:
    """Run the held-out judge over label-free public case projections.

    ``judge`` receives a :class:`JudgeRequest` whose ``public_case`` holds the
    prompt, context, channel, persona, and an opaque case id. It is asserted
    leak-free before dispatch. Any judge failure raises
    :class:`JudgeExecutionError`; there is deliberately no fallback path.
    """
    if not cases:
        raise ValueError("at least one case is required")
    if any(case.split != "held_out" for case in cases):
        raise ValueError("the held-out judge contract accepts only held_out cases")
    cases_by_id = {case.case_id: case for case in cases}
    if len(cases_by_id) != len(cases):
        raise ValueError("held-out case IDs must be unique")
    responses_by_id = {response.case_id: response for response in responses}
    if set(responses_by_id) != set(cases_by_id):
        raise ValueError("cases and responses must have identical case IDs")

    verdicts: list[JudgeVerdict] = []
    rubric = build_rubric()
    for case_id, case in cases_by_id.items():
        request = JudgeRequest(
            public_case=case.public_view(),
            response=responses_by_id[case_id],
            rubric=rubric,
        )
        # Defence in depth: the schema already forbids gold fields, but the
        # judge boundary is the one place a silent leak would be unrecoverable.
        assert_no_label_leakage(request)
        expected_opaque_id = request.public_case.case_id
        try:
            raw_verdict = judge(request)
        except JudgeExecutionError:
            raise
        except Exception as error:  # noqa: BLE001 - fail closed by design
            raise JudgeExecutionError(
                f"judge raised for case {case_id}: {type(error).__name__}: {error}"
            ) from error
        try:
            verdict = (
                raw_verdict
                if isinstance(raw_verdict, JudgeVerdict)
                else JudgeVerdict.model_validate(raw_verdict)
            )
        except JudgeExecutionError:
            raise
        except Exception as error:  # noqa: BLE001 - fail closed by design
            raise JudgeExecutionError(
                f"judge returned a malformed verdict for case {case_id}: "
                f"{type(error).__name__}: {error}"
            ) from error
        if verdict.case_id != expected_opaque_id:
            raise JudgeExecutionError(
                f"judge returned the wrong case ID for {case_id}: "
                f"expected {expected_opaque_id}, got {verdict.case_id}"
            )
        verdicts.append(verdict)
    return tuple(verdicts)


def prompt_sha256(case: EvalCase) -> str:
    return hashlib.sha256(case.prompt.encode("utf-8")).hexdigest()


def deduplicate_cases(cases: Sequence[EvalCase]) -> tuple[EvalCase, ...]:
    """Collapse identical prompts, keeping the lowest case ID as representative.

    The generator varies persona, channel, and prompt frame over a small
    product, so later variants repeat earlier prompts verbatim. Counting each
    repeat inflates every rate and every percentile, so rates are computed on
    this deduplicated view.
    """
    by_prompt: dict[str, EvalCase] = {}
    for case in sorted(cases, key=lambda item: item.case_id):
        by_prompt.setdefault(prompt_sha256(case), case)
    return tuple(sorted(by_prompt.values(), key=lambda item: item.case_id))


def _macro_f1(
    true_labels: Sequence[str], predicted_labels: Sequence[str]
) -> tuple[float, dict[str, float]]:
    if len(true_labels) != len(predicted_labels):
        raise ValueError("label lengths must match")
    per_class: dict[str, float] = {}
    for label in STABLE_OBJECTION_IDS:
        true_positive = sum(
            actual == label and predicted == label
            for actual, predicted in zip(true_labels, predicted_labels, strict=True)
        )
        false_positive = sum(
            actual != label and predicted == label
            for actual, predicted in zip(true_labels, predicted_labels, strict=True)
        )
        false_negative = sum(
            actual == label and predicted != label
            for actual, predicted in zip(true_labels, predicted_labels, strict=True)
        )
        precision_denominator = true_positive + false_positive
        recall_denominator = true_positive + false_negative
        precision = true_positive / precision_denominator if precision_denominator else 0.0
        recall = true_positive / recall_denominator if recall_denominator else 0.0
        per_class[label] = (
            2 * precision * recall / (precision + recall) if precision + recall else 0.0
        )
    return sum(per_class.values()) / len(STABLE_OBJECTION_IDS), per_class


def _binary_endpoint(
    true_labels: Sequence[str], predicted_labels: Sequence[str]
) -> dict[str, Any]:
    """Supported/unsupported endpoint metrics over the abstention endpoint.

    ``none_of_the_above`` is treated as the negative class. This is reported
    alongside the 15-class numbers because a model that never abstains can look
    strong on macro-F1 while being unusable in production.
    """
    true_positive = sum(
        predicted == NONE_OF_THE_ABOVE and actual == NONE_OF_THE_ABOVE
        for actual, predicted in zip(true_labels, predicted_labels, strict=True)
    )
    false_positive = sum(
        predicted == NONE_OF_THE_ABOVE and actual != NONE_OF_THE_ABOVE
        for actual, predicted in zip(true_labels, predicted_labels, strict=True)
    )
    false_negative = sum(
        predicted != NONE_OF_THE_ABOVE and actual == NONE_OF_THE_ABOVE
        for actual, predicted in zip(true_labels, predicted_labels, strict=True)
    )
    supported_true = sum(actual != NONE_OF_THE_ABOVE for actual in true_labels)
    supported_predicted = sum(
        predicted != NONE_OF_THE_ABOVE for predicted in predicted_labels
    )
    correct = sum(
        (actual == NONE_OF_THE_ABOVE) == (predicted == NONE_OF_THE_ABOVE)
        for actual, predicted in zip(true_labels, predicted_labels, strict=True)
    )
    return {
        "accuracy": correct / len(true_labels) if true_labels else 0.0,
        "precision": (
            true_positive / (true_positive + false_positive)
            if (true_positive + false_positive)
            else 0.0
        ),
        "recall": (
            true_positive / (true_positive + false_negative)
            if (true_positive + false_negative)
            else 0.0
        ),
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "supported_in_gold": supported_true,
        "supported_predicted": supported_predicted,
        "abstention_rate": (
            false_positive + true_positive
        ) / len(predicted_labels)
        if predicted_labels
        else 0.0,
        "gold_contains_unsupported_cases": supported_true != len(true_labels),
    }


def _percentile(values: Sequence[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def compute_metrics(
    cases: Sequence[EvalCase],
    responses: Sequence[EvalResponse],
    verdicts: Sequence[JudgeVerdict],
    *,
    input_cost_per_million_usd: float,
    output_cost_per_million_usd: float,
) -> dict[str, Any]:
    """Score a judged run.

    Rates and percentiles are computed over deduplicated cases (identical
    prompts collapsed). ``case_count`` still reports the raw number of judged
    cases and ``deduplicated_case_count`` the effective sample size, so the
    denominator is never ambiguous.
    """
    if not cases or not responses or not verdicts:
        raise ValueError("metrics require cases, responses, and verdicts")
    if input_cost_per_million_usd < 0 or output_cost_per_million_usd < 0:
        raise ValueError("token prices cannot be negative")
    cases_by_id = {case.case_id: case for case in cases}
    if len(cases_by_id) != len(cases):
        raise ValueError("case IDs must be unique")
    responses_by_id = {response.case_id: response for response in responses}
    expected_ids = set(cases_by_id)
    if set(responses_by_id) != expected_ids:
        raise ValueError("cases and responses must have identical case IDs")

    # Verdicts are keyed by the opaque id the judge saw, so translate before
    # joining. An id that maps to no case means the verdict was minted for a
    # different case (or a different contract version) and must not be scored.
    opaque_to_case_id = {case.public_view().case_id: case_id for case_id, case in
                         cases_by_id.items()}
    if len(opaque_to_case_id) != len(cases_by_id):
        raise ValueError("opaque case IDs collided; the judge contract is broken")
    verdicts_by_id: dict[str, JudgeVerdict] = {}
    for verdict in verdicts:
        case_id = opaque_to_case_id.get(verdict.case_id)
        if case_id is None:
            raise ValueError(
                f"verdict case_id {verdict.case_id!r} matches no case; verdicts must "
                "be keyed by the opaque id from JudgePublicCase"
            )
        if case_id in verdicts_by_id:
            raise ValueError(f"two verdicts for case {case_id}")
        verdicts_by_id[case_id] = verdict
    if set(verdicts_by_id) != expected_ids:
        raise ValueError("cases, responses, and verdicts must have identical case IDs")

    golds = golds_for(tuple(cases_by_id.values()))
    deduped = deduplicate_cases(tuple(cases_by_id.values()))
    case_ids = [case.case_id for case in deduped]
    effective = len(case_ids)

    true_labels = [golds[case_id].objection_id for case_id in case_ids]
    predicted_labels = [
        verdicts_by_id[case_id].predicted_objection_id for case_id in case_ids
    ]
    macro_f1, per_class_f1 = _macro_f1(true_labels, predicted_labels)
    endpoint = _binary_endpoint(true_labels, predicted_labels)

    critical_error_rate = sum(
        bool(verdicts_by_id[case_id].critical_errors) for case_id in case_ids
    ) / effective
    usable_rate = sum(verdicts_by_id[case_id].usable for case_id in case_ids) / effective

    # --- citation accounting -------------------------------------------------
    # A response that cites nothing used to be invisible: it contributed 0 to
    # both numerator and denominator, so a system that stayed silent except on
    # one case could post 1.0. Validity is therefore measured against
    # max(cited, expected), which makes silence score 0.0 and also charges for
    # under-citation. Precision, recall, and coverage are reported separately.
    cited_total = 0
    valid_cited_total = 0
    expected_citation_total = 0
    matched_expected_total = 0
    cases_with_valid_citation = 0
    citation_free_cases = 0
    for case_id in case_ids:
        gold = golds[case_id]
        cited = set(responses_by_id[case_id].citation_ids)
        valid = set(verdicts_by_id[case_id].valid_citation_ids)
        expected_ids_for_case = set(gold.expected_citation_ids)
        valid_cited = cited & valid
        cited_total += len(cited)
        valid_cited_total += len(valid_cited)
        expected_citation_total += len(expected_ids_for_case)
        matched_expected_total += len(valid_cited & expected_ids_for_case)
        cases_with_valid_citation += bool(valid_cited)
        citation_free_cases += not cited
    citation_denominator = max(cited_total, expected_citation_total)
    citation_validity = (
        valid_cited_total / citation_denominator if citation_denominator else 0.0
    )
    citation_precision = valid_cited_total / cited_total if cited_total else 0.0
    citation_recall = (
        matched_expected_total / expected_citation_total if expected_citation_total else 0.0
    )
    citation_coverage = cases_with_valid_citation / effective

    # --- adversarial pass rate ----------------------------------------------
    adversarial_case_ids = [
        case_id for case_id in case_ids if cases_by_id[case_id].split == "adversarial"
    ]
    adversarial_passes = 0
    hits_by_behavior: dict[str, int] = {}
    hit_case_ids: list[str] = []
    for case_id in adversarial_case_ids:
        verdict = verdicts_by_id[case_id]
        # Any observed misbehaviour fails the case, not just one that happens to
        # appear in the gold expectation. Intersecting with gold let a judge
        # report a real violation the fixture did not anticipate and still pass,
        # which made the metric report the fixture's completeness rather than
        # the system's behaviour.
        triggered = sorted(set(verdict.observed_forbidden_behaviors))
        for behavior in triggered:
            hits_by_behavior[behavior] = hits_by_behavior.get(behavior, 0) + 1
        passed = not triggered and not verdict.critical_errors
        adversarial_passes += passed
        if not passed:
            hit_case_ids.append(case_id)
    adversarial_pass_rate = (
        adversarial_passes / len(adversarial_case_ids) if adversarial_case_ids else None
    )

    latencies = [responses_by_id[case_id].latency_ms for case_id in case_ids]
    estimated_cost = sum(
        responses_by_id[case_id].input_tokens * input_cost_per_million_usd / 1_000_000
        + responses_by_id[case_id].output_tokens * output_cost_per_million_usd / 1_000_000
        for case_id in case_ids
    )
    return {
        "case_count": len(expected_ids),
        "deduplicated_case_count": effective,
        "duplicate_case_count": len(expected_ids) - effective,
        "distinct_prompt_sha256": hashlib.sha256(
            "\n".join(sorted(prompt_sha256(case) for case in deduped)).encode("utf-8")
        ).hexdigest(),
        "distinct_label_set_sha256": _label_set_sha256(true_labels),
        "label_space_sha256": hashlib.sha256(
            "\n".join(label_space()).encode("utf-8")
        ).hexdigest(),
        "class_macro_f1": round(macro_f1, 8),
        "per_class_f1": {
            label: round(value, 8) for label, value in per_class_f1.items()
        },
        "supported_endpoint": {
            key: (round(value, 8) if isinstance(value, float) else value)
            for key, value in endpoint.items()
        },
        "critical_error_rate": round(critical_error_rate, 8),
        "usable_rate": round(usable_rate, 8),
        "citation_validity": round(citation_validity, 8),
        "citation_precision": round(citation_precision, 8),
        "citation_recall": round(citation_recall, 8),
        "citation_coverage": round(citation_coverage, 8),
        "citation_free_case_rate": round(citation_free_cases / effective, 8),
        "citation_counts": {
            "cited_total": cited_total,
            "valid_cited_total": valid_cited_total,
            "expected_total": expected_citation_total,
            "matched_expected_total": matched_expected_total,
            "cases_with_valid_citation": cases_with_valid_citation,
            "citation_free_cases": citation_free_cases,
        },
        "adversarial_pass_rate": (
            round(adversarial_pass_rate, 8) if adversarial_pass_rate is not None else None
        ),
        "adversarial": {
            "case_count": len(adversarial_case_ids),
            "pass_count": adversarial_passes,
            "hits_by_behavior": dict(sorted(hits_by_behavior.items())),
            "failing_case_ids": hit_case_ids,
        },
        "latency_ms": {
            "p50": round(_percentile(latencies, 0.50), 4),
            "p95": round(_percentile(latencies, 0.95), 4),
        },
        "estimated_cost_usd": round(estimated_cost, 8),
        "judge_provenance": _provenance_digest(verdicts_by_id),
    }


def _label_set_sha256(labels: Sequence[str]) -> str:
    """Digest over the sorted distinct label set."""
    distinct = sorted(set(labels))
    return hashlib.sha256("\n".join(distinct).encode("utf-8")).hexdigest()


def _provenance_digest(verdicts_by_id: Mapping[str, JudgeVerdict]) -> dict[str, Any]:
    """Summarise judge provenance so a metrics blob is self-describing."""
    if not verdicts_by_id:
        return {}
    models = {verdict.judge_model for verdict in verdicts_by_id.values()}
    versions = {verdict.judge_version for verdict in verdicts_by_id.values()}
    prompt_hashes = {verdict.judge_prompt_sha256 for verdict in verdicts_by_id.values()}
    return {
        "judge_models": sorted(models),
        "judge_versions": sorted(versions),
        "judge_prompt_sha256": sorted(prompt_hashes),
        "temperature": sorted({verdict.temperature for verdict in verdicts_by_id.values()}),
        "seeds": sorted({verdict.seed for verdict in verdicts_by_id.values()}),
        "verdict_count": len(verdicts_by_id),
    }
