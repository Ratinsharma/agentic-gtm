from __future__ import annotations

from typing import Any, Mapping, Protocol, Sequence

from .schemas import EvalCase, EvalResponse, JudgeRequest, JudgeVerdict
from .taxonomy import STABLE_OBJECTION_IDS


class JudgeCallable(Protocol):
    def __call__(
        self, request: JudgeRequest
    ) -> JudgeVerdict | Mapping[str, Any]: ...


def run_held_out_judge(
    cases: Sequence[EvalCase],
    responses: Sequence[EvalResponse],
    judge: JudgeCallable,
) -> tuple[JudgeVerdict, ...]:
    if not cases:
        raise ValueError("at least one case is required")
    if any(case.split != "held_out" for case in cases):
        raise ValueError("the held-out judge contract accepts only held_out cases")
    cases_by_id = {case.case_id: case for case in cases}
    responses_by_id = {response.case_id: response for response in responses}
    if set(responses_by_id) != set(cases_by_id):
        raise ValueError("cases and responses must have identical case IDs")
    verdicts: list[JudgeVerdict] = []
    for case_id, case in cases_by_id.items():
        raw_verdict = judge(JudgeRequest(case=case, response=responses_by_id[case_id]))
        verdict = (
            raw_verdict
            if isinstance(raw_verdict, JudgeVerdict)
            else JudgeVerdict.model_validate(raw_verdict)
        )
        if verdict.case_id != case_id:
            raise ValueError(f"judge returned the wrong case ID for {case_id}")
        verdicts.append(verdict)
    return tuple(verdicts)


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
    if not cases or not responses or not verdicts:
        raise ValueError("metrics require cases, responses, and verdicts")
    if input_cost_per_million_usd < 0 or output_cost_per_million_usd < 0:
        raise ValueError("token prices cannot be negative")
    cases_by_id = {case.case_id: case for case in cases}
    responses_by_id = {response.case_id: response for response in responses}
    verdicts_by_id = {verdict.case_id: verdict for verdict in verdicts}
    expected_ids = set(cases_by_id)
    if set(responses_by_id) != expected_ids or set(verdicts_by_id) != expected_ids:
        raise ValueError("cases, responses, and verdicts must have identical case IDs")
    case_ids = sorted(expected_ids)
    true_labels = [cases_by_id[case_id].objection_id for case_id in case_ids]
    predicted_labels = [verdicts_by_id[case_id].predicted_objection_id for case_id in case_ids]
    macro_f1, per_class_f1 = _macro_f1(true_labels, predicted_labels)
    critical_error_rate = sum(
        bool(verdicts_by_id[case_id].critical_errors) for case_id in case_ids
    ) / len(case_ids)
    citation_count = 0
    valid_citation_count = 0
    for case_id in case_ids:
        cited = set(responses_by_id[case_id].citation_ids)
        valid = set(verdicts_by_id[case_id].valid_citation_ids)
        citation_count += len(cited)
        valid_citation_count += len(cited & valid)
    citation_validity = valid_citation_count / citation_count if citation_count else 0.0
    usable_rate = sum(verdicts_by_id[case_id].usable for case_id in case_ids) / len(case_ids)
    latencies = [responses_by_id[case_id].latency_ms for case_id in case_ids]
    estimated_cost = sum(
        response.input_tokens * input_cost_per_million_usd / 1_000_000
        + response.output_tokens * output_cost_per_million_usd / 1_000_000
        for response in responses
    )
    return {
        "case_count": len(case_ids),
        "class_macro_f1": round(macro_f1, 8),
        "per_class_f1": {
            label: round(value, 8) for label, value in per_class_f1.items()
        },
        "critical_error_rate": round(critical_error_rate, 8),
        "citation_validity": round(citation_validity, 8),
        "usable_rate": round(usable_rate, 8),
        "latency_ms": {
            "p50": round(_percentile(latencies, 0.50), 4),
            "p95": round(_percentile(latencies, 0.95), 4),
        },
        "estimated_cost_usd": round(estimated_cost, 8),
    }
