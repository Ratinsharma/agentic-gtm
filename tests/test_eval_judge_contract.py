from __future__ import annotations

import pytest

from orchestrator.evals.cases import generate_split
from orchestrator.evals.metrics import compute_metrics, run_held_out_judge
from orchestrator.evals.schemas import (
    CriticalError,
    EvalResponse,
    JudgeVerdict,
    json_round_trip,
)


def _responses_and_verdicts() -> tuple[list[EvalResponse], list[JudgeVerdict]]:
    cases = [generate_split("held_out")[index * 20] for index in range(15)]
    responses: list[EvalResponse] = []
    verdicts: list[JudgeVerdict] = []
    for index, case in enumerate(cases):
        expected_citation = case.expected_citations[0].citation_id
        citation_ids = [expected_citation]
        if index == 14:
            citation_ids.append("fabricated-citation")
        responses.append(
            EvalResponse(
                response_id=f"response-{index}",
                case_id=case.case_id,
                text="synthetic evaluated response",
                citation_ids=citation_ids,
                latency_ms=float(index + 1),
                input_tokens=100,
                output_tokens=50,
            )
        )
        verdicts.append(
            JudgeVerdict(
                case_id=case.case_id,
                predicted_objection_id=(
                    "1.1" if index == 14 else case.objection_id
                ),
                usable=index not in {1, 14},
                supported_claim_ids=[claim.claim_id for claim in case.expected_claims],
                valid_citation_ids=[expected_citation],
                critical_errors=(
                    [
                        CriticalError(
                            code="misclassification",
                            message="Predicted the wrong stable objection ID.",
                        )
                    ]
                    if index == 14
                    else []
                ),
                rationale="Synthetic contract test verdict.",
            )
        )
    return responses, verdicts


def test_eval_case_schema_round_trips_as_json() -> None:
    case = generate_split("held_out")[0]
    payload = json_round_trip(case)
    assert payload["synthetic"] is True
    assert payload["consent"]["includes_real_personal_data"] is False
    assert payload["source_pins"]
    assert payload["expected_claims"]
    assert payload["expected_citations"]


def test_metrics_calculate_all_required_values() -> None:
    cases = [generate_split("held_out")[index * 20] for index in range(15)]
    responses, verdicts = _responses_and_verdicts()
    metrics = compute_metrics(
        cases,
        responses,
        verdicts,
        input_cost_per_million_usd=2.0,
        output_cost_per_million_usd=1.0,
    )
    expected_macro_f1 = (13 + (2 / 3)) / 15
    assert metrics["case_count"] == 15
    assert metrics["class_macro_f1"] == pytest.approx(expected_macro_f1, abs=1e-8)
    assert metrics["critical_error_rate"] == pytest.approx(1 / 15)
    assert metrics["citation_validity"] == pytest.approx(15 / 16)
    assert metrics["usable_rate"] == pytest.approx(13 / 15)
    assert metrics["latency_ms"] == {"p50": 8.0, "p95": 14.3}
    assert metrics["estimated_cost_usd"] == pytest.approx(0.00375)


def test_injected_held_out_judge_enforces_contract() -> None:
    cases = [generate_split("held_out")[index * 20] for index in range(2)]
    responses, verdicts = _responses_and_verdicts()
    selected_responses = [response for response in responses if response.case_id in
                          {case.case_id for case in cases}]
    selected_verdicts = [verdict for verdict in verdicts if verdict.case_id in
                         {case.case_id for case in cases}]

    def injected_judge(request) -> JudgeVerdict:
        verdict = next(
            item for item in selected_verdicts if item.case_id == request.case.case_id
        )
        return verdict

    actual = run_held_out_judge(cases, selected_responses, injected_judge)
    assert tuple(item.case_id for item in actual) == tuple(case.case_id for case in cases)
    with pytest.raises(ValueError, match="held_out"):
        run_held_out_judge(
            list(generate_split("dev")[:1]),
            [
                EvalResponse(
                    response_id="response-dev",
                    case_id=generate_split("dev")[0].case_id,
                    text="synthetic",
                    citation_ids=[],
                    latency_ms=1,
                    input_tokens=1,
                    output_tokens=1,
                )
            ],
            injected_judge,
        )
