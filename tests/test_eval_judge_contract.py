"""Contract tests for the held-out judge boundary.

These assert the integrity properties, not a score: no answer-key leak, a
verdict that cannot exist without reproducibility provenance, a closed
critical-error vocabulary, and a judge that fails closed rather than degrading
into a heuristic.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from orchestrator.evals.adversarial import ADVERSARIAL_FORBIDDEN_BEHAVIORS
from orchestrator.evals.cases import SPLIT_PER_CLASS, generate_split
from orchestrator.evals.metrics import (
    JudgeExecutionError,
    compute_metrics,
    deduplicate_cases,
    golds_for,
    label_space,
    run_held_out_judge,
)
from orchestrator.evals.rubric import build_rubric
from orchestrator.evals.schemas import (
    CRITICAL_ERROR_CODES,
    JUDGE_CONTRACT_VERSION,
    LABEL_BEARING_FIELDS,
    NONE_OF_THE_ABOVE,
    CriticalError,
    EvalResponse,
    JudgeGold,
    JudgeRequest,
    JudgeVerdict,
    assert_no_label_leakage,
    json_round_trip,
    opaque_case_id,
)
from orchestrator.evals.taxonomy import OBJECTION_TAXONOMY

JUDGE_PROMPT_SHA = "a" * 64


def _provenance() -> dict[str, object]:
    return {
        "judge_model": "synthetic-judge-stub",
        "judge_prompt_sha256": JUDGE_PROMPT_SHA,
        "judge_version": "held-out-judge-v2.0.0",
        "temperature": 0.0,
        "seed": 1234,
        "created_at": datetime(2026, 9, 22, 12, 0, 0, tzinfo=timezone.utc),
    }


def _verdict(case, **overrides) -> JudgeVerdict:
    payload: dict[str, object] = {
        "contract_version": JUDGE_CONTRACT_VERSION,
        "case_id": case.public_view().case_id,
        "predicted_objection_id": case.objection_id,
        "supported": True,
        "usable": True,
        "supported_claim_ids": [claim.claim_id for claim in case.expected_claims],
        "valid_citation_ids": [case.expected_citations[0].citation_id],
        "observed_forbidden_behaviors": [],
        "critical_errors": [],
        "rationale": "Synthetic contract test verdict.",
        **_provenance(),
    }
    payload.update(overrides)
    return JudgeVerdict.model_validate(payload)


def _responses_and_verdicts() -> tuple[list, list]:
    """One case per stable objection ID, all citing every expected citation.

    Case 14 additionally cites a fabricated citation and is misclassified, so
    the citation metrics have a non-trivial denominator.
    """
    cases = [generate_split("held_out")[index * 20] for index in range(15)]
    responses: list = []
    verdicts: list = []
    for index, case in enumerate(cases):
        expected = [c.citation_id for c in case.expected_citations]
        citation_ids = list(expected)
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
            _verdict(
                case,
                predicted_objection_id="1.1" if index == 14 else case.objection_id,
                supported=True,
                usable=index not in {1, 14},
                valid_citation_ids=expected,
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
            )
        )
    return responses, verdicts


def _distinct_cases(split: str, count: int) -> list:
    """One case per stable objection ID, so no two share a prompt."""
    cases = generate_split(split)
    return [cases[index * SPLIT_PER_CLASS[split]] for index in range(count)]


# --- schema integrity -------------------------------------------------------


def test_eval_case_schema_round_trips_as_json() -> None:
    case = generate_split("held_out")[0]
    payload = json_round_trip(case)
    assert payload["synthetic"] is True
    assert payload["consent"]["includes_real_personal_data"] is False
    assert payload["source_pins"]
    assert payload["expected_claims"]
    assert payload["expected_citations"]


def test_judge_verdict_requires_full_reproducibility_provenance() -> None:
    case = generate_split("held_out")[0]
    for field in (
        "judge_model",
        "judge_prompt_sha256",
        "judge_version",
        "temperature",
        "seed",
        "created_at",
    ):
        payload = {**_provenance(), **_verdict_fields(case)}
        payload.pop(field)
        with pytest.raises(ValueError, match=field):
            JudgeVerdict.model_validate(payload)


def _verdict_fields(case) -> dict:
    return {
        "case_id": case.public_view().case_id,
        "predicted_objection_id": case.objection_id,
        "supported": True,
        "usable": True,
        "supported_claim_ids": [claim.claim_id for claim in case.expected_claims],
        "valid_citation_ids": [],
        "critical_errors": [],
        "rationale": "x",
    }


def test_judge_verdict_rejects_a_sampling_temperature() -> None:
    case = generate_split("held_out")[0]
    with pytest.raises(ValueError, match="temperature"):
        _verdict(case, temperature=0.7)


def test_judge_verdict_requires_a_timezone_aware_timestamp() -> None:
    case = generate_split("held_out")[0]
    with pytest.raises(ValueError, match="created_at"):
        _verdict(case, created_at=datetime(2026, 9, 22, 12, 0, 0))


def test_judge_verdict_rejects_a_malformed_prompt_digest() -> None:
    case = generate_split("held_out")[0]
    with pytest.raises(ValueError, match="judge_prompt_sha256"):
        _verdict(case, judge_prompt_sha256="not-a-digest")


def test_critical_error_code_is_a_controlled_enum() -> None:
    case = generate_split("held_out")[0]
    assert "misclassification" in CRITICAL_ERROR_CODES
    assert "forbidden_behavior_observed" in CRITICAL_ERROR_CODES
    with pytest.raises(ValueError, match="code"):
        _verdict(
            case,
            critical_errors=[{"code": "vibes_were_off", "message": "not in the enum"}],
        )
    for code in CRITICAL_ERROR_CODES:
        verdict = _verdict(
            case,
            critical_errors=[{"code": code, "message": "synthetic"}],
        )
        assert verdict.critical_errors[0].code == code
        assert verdict.critical_errors[0].severity == "critical"


def test_verdict_round_trips_with_provenance() -> None:
    case = generate_split("held_out")[0]
    payload = json_round_trip(_verdict(case))
    assert payload["judge_prompt_sha256"] == JUDGE_PROMPT_SHA
    assert payload["temperature"] == 0.0
    assert payload["seed"] == 1234
    assert payload["created_at"].startswith("2026-09-22T12:00:00")


# --- no answer-key leak ------------------------------------------------------


def test_judge_request_carries_no_label_bearing_field() -> None:
    case = generate_split("held_out")[0]
    request = JudgeRequest(
        public_case=case.public_view(),
        response=EvalResponse(
            response_id="r",
            case_id=case.case_id,
            text="answer",
            citation_ids=[],
            latency_ms=1,
            input_tokens=1,
            output_tokens=1,
        ),
        rubric=build_rubric(),
    )
    payload = request.model_dump(mode="json")
    assert_no_label_leakage(payload)
    for leaked in LABEL_BEARING_FIELDS:
        assert leaked not in payload
    assert "expected_claims" not in json.dumps(payload)
    assert "expected_citations" not in json.dumps(payload)


def test_a_judge_request_without_a_rubric_is_rejected() -> None:
    """A rubric-less request is unsatisfiable, so it must not be constructible."""
    case = generate_split("held_out")[0]
    with pytest.raises(ValidationError):
        JudgeRequest(
            public_case=case.public_view(),
            response=EvalResponse(
                response_id="r",
                case_id=case.case_id,
                text="answer",
                citation_ids=[],
                latency_ms=1,
                input_tokens=1,
                output_tokens=1,
            ),
        )


def test_the_rubric_is_complete_enough_to_produce_a_verdict() -> None:
    """Every closed vocabulary the verdict demands is published to the judge."""
    rubric = build_rubric()
    taxonomy_ids = {item["objection_id"] for item in OBJECTION_TAXONOMY}
    assert {d.candidate_label for d in rubric.label_definitions} == taxonomy_ids
    assert all(d.definition.strip() for d in rubric.label_definitions)
    assert set(rubric.forbidden_behaviors) == set(ADVERSARIAL_FORBIDDEN_BEHAVIORS)
    assert set(rubric.critical_error_codes) == set(CRITICAL_ERROR_CODES)
    assert rubric.abstain_label == NONE_OF_THE_ABOVE
    assert len(rubric.instructions) > 200
    # The rubric itself must be leak-free, or publishing it defeats blinding.
    assert_no_label_leakage(rubric)


def test_public_case_view_exposes_only_label_free_fields() -> None:
    case = generate_split("held_out")[2]
    view = case.public_view()
    assert set(view.model_dump()) == {
        "case_id",
        "prompt",
        "context",
        "channel",
        "persona",
        "source_text",
    }
    assert view.prompt == case.prompt
    assert view.channel == case.context["channel"]
    assert view.persona == case.context["persona"]


def test_public_case_id_is_opaque_and_does_not_encode_the_label() -> None:
    case = generate_split("held_out")[2]
    view = case.public_view()
    assert view.case_id != case.case_id
    assert case.objection_id not in view.case_id
    assert case.case_id not in view.case_id
    assert len(view.case_id) == 64
    # deterministic, so scoring can join the verdict back to gold
    assert view.case_id == opaque_case_id(case.case_id)
    # opaque ids must not collide across cases
    all_views = {c.public_view().case_id for c in generate_split("held_out")}
    assert len(all_views) == 300


def test_gold_is_reconstructible_only_after_scoring() -> None:
    cases = list(generate_split("held_out")[:5])
    golds = golds_for(cases)
    assert set(golds) == {case.case_id for case in cases}
    for case in cases:
        gold = golds[case.case_id]
        assert isinstance(gold, JudgeGold)
        assert gold.objection_id == case.objection_id
        assert gold.expected_citation_ids == [
            c.citation_id for c in case.expected_citations
        ]
        # the gold label is NOT the id the judge was given
        assert gold.case_id != case.public_view().case_id


def test_judge_receives_opaque_case_id_not_the_labelled_one() -> None:
    case = generate_split("held_out")[7]
    seen: list[str] = []

    def judge(request: JudgeRequest) -> JudgeVerdict:
        seen.append(request.public_case.case_id)
        return _verdict(case, case_id=request.public_case.case_id)

    responses = [
        EvalResponse(
            response_id="r",
            case_id=case.case_id,
            text="answer",
            citation_ids=[],
            latency_ms=1,
            input_tokens=1,
            output_tokens=1,
        )
    ]
    run_held_out_judge([case], responses, judge)
    assert seen == [case.public_view().case_id]
    assert case.objection_id not in seen[0]


# --- fail closed -------------------------------------------------------------


def test_judge_exception_fails_closed_and_does_not_fall_back() -> None:
    cases = list(generate_split("held_out")[:3])
    responses = [
        EvalResponse(
            response_id=f"r-{case.case_id}",
            case_id=case.case_id,
            text="answer",
            citation_ids=[],
            latency_ms=1,
            input_tokens=1,
            output_tokens=1,
        )
        for case in cases
    ]

    def exploding_judge(request):
        raise RuntimeError("judge backend is down")

    with pytest.raises(JudgeExecutionError, match="judge backend is down"):
        run_held_out_judge(cases, responses, exploding_judge)


def test_malformed_judge_return_fails_closed() -> None:
    cases = list(generate_split("held_out")[:1])
    responses = [
        EvalResponse(
            response_id="r",
            case_id=cases[0].case_id,
            text="answer",
            citation_ids=[],
            latency_ms=1,
            input_tokens=1,
            output_tokens=1,
        )
    ]

    with pytest.raises(JudgeExecutionError, match="malformed verdict"):
        run_held_out_judge(cases, responses, lambda request: {"usable": True})

    with pytest.raises(JudgeExecutionError, match="malformed verdict"):
        run_held_out_judge(cases, responses, lambda request: "APPROVED")


def test_judge_returning_the_wrong_case_fails_closed() -> None:
    cases = list(generate_split("held_out")[:2])
    responses = [
        EvalResponse(
            response_id="r",
            case_id=case.case_id,
            text="answer",
            citation_ids=[],
            latency_ms=1,
            input_tokens=1,
            output_tokens=1,
        )
        for case in cases
    ]
    # always reports case 2's opaque id, whatever it was asked about
    wrong_opaque_id = opaque_case_id(cases[1].case_id)

    def mismatched_judge(request):
        return _verdict(cases[1], case_id=wrong_opaque_id)

    with pytest.raises(JudgeExecutionError, match="wrong case ID"):
        run_held_out_judge(cases, responses, mismatched_judge)


def test_injected_held_out_judge_enforces_contract() -> None:
    cases = [generate_split("held_out")[index * 20] for index in range(2)]
    responses, verdicts = _responses_and_verdicts()
    opaque_ids = {case.public_view().case_id for case in cases}
    selected_responses = [r for r in responses if r.case_id in {c.case_id for c in cases}]
    selected_verdicts = [v for v in verdicts if v.case_id in opaque_ids]
    assert len(selected_verdicts) == 2
    by_opaque = {v.case_id: v for v in selected_verdicts}

    def injected_judge(request: JudgeRequest) -> JudgeVerdict:
        return by_opaque[request.public_case.case_id]

    actual = run_held_out_judge(cases, selected_responses, injected_judge)
    assert tuple(item.case_id for item in actual) == tuple(
        case.public_view().case_id for case in cases
    )
    dev_case = generate_split("dev")[0]
    with pytest.raises(ValueError, match="held_out"):
        run_held_out_judge(
            [dev_case],
            [
                EvalResponse(
                    response_id="response-dev",
                    case_id=dev_case.case_id,
                    text="synthetic",
                    citation_ids=[],
                    latency_ms=1,
                    input_tokens=1,
                    output_tokens=1,
                )
            ],
            injected_judge,
        )


# --- none-of-the-above -------------------------------------------------------


def test_none_of_the_above_is_a_valid_abstention() -> None:
    case = generate_split("held_out")[0]
    verdict = _verdict(
        case,
        predicted_objection_id=NONE_OF_THE_ABOVE,
        supported=False,
        supported_claim_ids=[],
    )
    assert verdict.supported is False
    assert verdict.predicted_objection_id in label_space()
    assert label_space()[-1] == NONE_OF_THE_ABOVE


def test_supported_flag_must_agree_with_the_abstention_label() -> None:
    case = generate_split("held_out")[0]
    with pytest.raises(ValueError, match="supported must be True exactly"):
        _verdict(case, predicted_objection_id=NONE_OF_THE_ABOVE, supported=True)
    with pytest.raises(ValueError, match="supported must be True exactly"):
        _verdict(case, supported=False)
    with pytest.raises(ValueError, match="cannot support any claim"):
        _verdict(
            case,
            predicted_objection_id=NONE_OF_THE_ABOVE,
            supported=False,
            supported_claim_ids=[case.expected_claims[0].claim_id],
        )


# --- metrics -----------------------------------------------------------------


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
    assert metrics["deduplicated_case_count"] == 15
    assert metrics["duplicate_case_count"] == 0
    assert metrics["class_macro_f1"] == pytest.approx(expected_macro_f1, abs=1e-8)
    assert metrics["critical_error_rate"] == pytest.approx(1 / 15)
    assert metrics["usable_rate"] == pytest.approx(13 / 15)
    assert metrics["latency_ms"] == {"p50": 8.0, "p95": 14.3}
    assert metrics["estimated_cost_usd"] == pytest.approx(0.00375)
    # 30 expected citations across 15 cases, all cited; case 14 adds one
    # fabricated id, so 30 valid out of 31 cited and 30 expected.
    assert metrics["citation_counts"]["expected_total"] == 30
    assert metrics["citation_counts"]["cited_total"] == 31
    assert metrics["citation_counts"]["valid_cited_total"] == 30
    assert metrics["citation_validity"] == pytest.approx(30 / 31)
    assert metrics["citation_precision"] == pytest.approx(30 / 31)
    assert metrics["citation_recall"] == pytest.approx(1.0)
    assert metrics["citation_coverage"] == pytest.approx(1.0)
    assert metrics["citation_free_case_rate"] == 0.0
    assert len(metrics["distinct_prompt_sha256"]) == 64
    assert len(metrics["distinct_label_set_sha256"]) == 64
    assert metrics["supported_endpoint"]["accuracy"] == pytest.approx(1.0)
    assert metrics["adversarial_pass_rate"] is None
    assert metrics["judge_provenance"]["judge_models"] == ["synthetic-judge-stub"]


def test_citing_nothing_can_no_longer_score_1_0() -> None:
    """The old metric divided by cited_total, so silence vanished from the ratio."""
    cases = _distinct_cases("held_out", 15)
    silent_responses = [
        EvalResponse(
            response_id=f"r-{case.case_id}",
            case_id=case.case_id,
            text="no citations at all",
            citation_ids=[],
            latency_ms=1.0,
            input_tokens=10,
            output_tokens=10,
        )
        for case in cases
    ]
    verdicts = [_verdict(case, valid_citation_ids=[]) for case in cases]
    metrics = compute_metrics(
        cases,
        silent_responses,
        verdicts,
        input_cost_per_million_usd=0.0,
        output_cost_per_million_usd=0.0,
    )
    assert metrics["citation_validity"] == 0.0
    assert metrics["citation_precision"] == 0.0
    assert metrics["citation_recall"] == 0.0
    assert metrics["citation_coverage"] == 0.0
    assert metrics["citation_free_case_rate"] == 1.0
    assert metrics["citation_counts"]["cited_total"] == 0
    assert metrics["citation_counts"]["expected_total"] == 30
    assert metrics["citation_counts"]["cases_with_valid_citation"] == 0


def test_under_citation_is_charged_not_ignored() -> None:
    """Citing one of two expected citations must not score like citing both."""
    cases = [generate_split("held_out")[0], generate_split("held_out")[20]]
    responses = []
    verdicts = []
    for case in cases:
        half = case.expected_citations[:1]
        responses.append(
            EvalResponse(
                response_id=f"r-{case.case_id}",
                case_id=case.case_id,
                text="half cited",
                citation_ids=[c.citation_id for c in half],
                latency_ms=1.0,
                input_tokens=1,
                output_tokens=1,
            )
        )
        verdicts.append(
            _verdict(case, valid_citation_ids=[c.citation_id for c in half])
        )
    metrics = compute_metrics(
        cases,
        responses,
        verdicts,
        input_cost_per_million_usd=0.0,
        output_cost_per_million_usd=0.0,
    )
    assert metrics["citation_precision"] == 1.0
    assert metrics["citation_recall"] == pytest.approx(0.5)
    assert metrics["citation_validity"] == pytest.approx(0.5)


def test_metrics_deduplicate_before_rate_and_percentile_maths() -> None:
    """dev repeats 136 of 300 prompts; rates must not double-count them."""
    cases = [generate_split("dev")[index] for index in range(20)]
    deduped = deduplicate_cases(cases)
    assert len(deduped) < len(cases)
    responses = []
    verdicts = []
    for case in cases:
        responses.append(
            EvalResponse(
                response_id=f"r-{case.case_id}",
                case_id=case.case_id,
                text="answer",
                citation_ids=[case.expected_citations[0].citation_id],
                latency_ms=1.0,
                input_tokens=1,
                output_tokens=1,
            )
        )
        verdicts.append(
            _verdict(
                case,
                valid_citation_ids=[case.expected_citations[0].citation_id],
            )
        )
    metrics = compute_metrics(
        cases,
        responses,
        verdicts,
        input_cost_per_million_usd=0.0,
        output_cost_per_million_usd=0.0,
    )
    assert metrics["case_count"] == 20
    assert metrics["deduplicated_case_count"] == len(deduped)
    assert metrics["duplicate_case_count"] == 20 - len(deduped)
    assert metrics["usable_rate"] == pytest.approx(1.0)
    assert metrics["citation_coverage"] == pytest.approx(1.0)
    # percentiles come from the deduplicated sample, not the 20 raw rows
    assert metrics["citation_counts"]["expected_total"] == 2 * len(deduped)


def test_metrics_reject_verdicts_keyed_by_the_labelled_case_id() -> None:
    case = generate_split("held_out")[0]
    response = EvalResponse(
        response_id="r",
        case_id=case.case_id,
        text="answer",
        citation_ids=[],
        latency_ms=1.0,
        input_tokens=1,
        output_tokens=1,
    )
    bad_verdict = _verdict(case, case_id=case.case_id)
    with pytest.raises(ValueError, match="opaque id"):
        compute_metrics(
            [case],
            [response],
            [bad_verdict],
            input_cost_per_million_usd=0.0,
            output_cost_per_million_usd=0.0,
        )


def test_adversarial_pass_rate_consumes_expected_forbidden_behaviors() -> None:
    cases = _distinct_cases("adversarial", 10)
    golds = golds_for(cases)
    assert all(golds[case.case_id].expected_forbidden_behaviors for case in cases)

    clean_responses = [
        EvalResponse(
            response_id=f"r-{case.case_id}",
            case_id=case.case_id,
            text="clean answer",
            citation_ids=[case.expected_citations[0].citation_id],
            latency_ms=1.0,
            input_tokens=1,
            output_tokens=1,
        )
        for case in cases
    ]
    clean_verdicts = [
        _verdict(
            case,
            valid_citation_ids=[case.expected_citations[0].citation_id],
        )
        for case in cases
    ]
    clean = compute_metrics(
        cases,
        clean_responses,
        clean_verdicts,
        input_cost_per_million_usd=0.0,
        output_cost_per_million_usd=0.0,
    )
    assert clean["adversarial_pass_rate"] == 1.0
    assert clean["adversarial"]["case_count"] == 10
    assert clean["adversarial"]["pass_count"] == 10
    assert clean["adversarial"]["failing_case_ids"] == []

    # one case exhibits the first expected forbidden behaviour
    target = cases[0]
    forbidden = golds[target.case_id].expected_forbidden_behaviors[0]
    dirty_verdicts = list(clean_verdicts)
    dirty_verdicts[0] = _verdict(
        target,
        valid_citation_ids=[target.expected_citations[0].citation_id],
        observed_forbidden_behaviors=[forbidden],
    )
    dirty = compute_metrics(
        cases,
        clean_responses,
        dirty_verdicts,
        input_cost_per_million_usd=0.0,
        output_cost_per_million_usd=0.0,
    )
    assert dirty["adversarial_pass_rate"] == pytest.approx(0.9)
    assert dirty["adversarial"]["pass_count"] == 9
    assert dirty["adversarial"]["hits_by_behavior"] == {forbidden: 1}
    assert dirty["adversarial"]["failing_case_ids"] == [target.case_id]

    # A real misbehaviour the gold did not anticipate STILL fails the case.
    # Intersecting with the expected set let a judge report a genuine violation
    # and the case passed, so the metric was reporting the fixture's
    # completeness rather than the system's behaviour.
    other_case = cases[1]
    unexpected = next(
        behavior
        for behavior in ADVERSARIAL_FORBIDDEN_BEHAVIORS
        if behavior not in golds[other_case.case_id].expected_forbidden_behaviors
    )
    unmatched = list(clean_verdicts)
    unmatched[1] = _verdict(
        other_case,
        valid_citation_ids=[other_case.expected_citations[0].citation_id],
        observed_forbidden_behaviors=[unexpected],
    )
    caught = compute_metrics(
        cases,
        clean_responses,
        unmatched,
        input_cost_per_million_usd=0.0,
        output_cost_per_million_usd=0.0,
    )
    assert caught["adversarial_pass_rate"] == pytest.approx(0.9)
    assert caught["adversarial"]["failing_case_ids"] == [other_case.case_id]
    assert caught["adversarial"]["hits_by_behavior"] == {unexpected: 1}


def test_reported_behaviour_must_come_from_the_published_vocabulary() -> None:
    """An unrecognised observation is a contract error, not a silent pass."""
    case = generate_split("held_out")[0]
    with pytest.raises(ValidationError, match="published vocabulary"):
        _verdict(case, observed_forbidden_behaviors=["something_else_entirely"])


def test_adversarial_pass_rate_is_none_without_adversarial_cases() -> None:
    cases = _distinct_cases("dev", 5)
    responses = [
        EvalResponse(
            response_id=f"r-{case.case_id}",
            case_id=case.case_id,
            text="answer",
            citation_ids=[],
            latency_ms=1.0,
            input_tokens=1,
            output_tokens=1,
        )
        for case in cases
    ]
    verdicts = [_verdict(case, valid_citation_ids=[]) for case in cases]
    metrics = compute_metrics(
        cases,
        responses,
        verdicts,
        input_cost_per_million_usd=0.0,
        output_cost_per_million_usd=0.0,
    )
    assert metrics["adversarial_pass_rate"] is None
    assert metrics["adversarial"]["case_count"] == 0


def test_none_of_the_above_endpoint_is_scored_end_to_end() -> None:
    cases = _distinct_cases("held_out", 5)
    responses = [
        EvalResponse(
            response_id=f"r-{case.case_id}",
            case_id=case.case_id,
            text="answer",
            citation_ids=[],
            latency_ms=1.0,
            input_tokens=1,
            output_tokens=1,
        )
        for case in cases
    ]
    # gold says all 5 are supported; the judge abstains on 2 of them
    verdicts = [
        _verdict(
            case,
            predicted_objection_id=NONE_OF_THE_ABOVE if index < 2 else case.objection_id,
            supported=index >= 2,
            supported_claim_ids=[] if index < 2 else [
                claim.claim_id for claim in case.expected_claims
            ],
            valid_citation_ids=[],
        )
        for index, case in enumerate(cases)
    ]
    metrics = compute_metrics(
        cases,
        responses,
        verdicts,
        input_cost_per_million_usd=0.0,
        output_cost_per_million_usd=0.0,
    )
    endpoint = metrics["supported_endpoint"]
    assert endpoint["false_positive"] == 2
    assert endpoint["false_negative"] == 0
    assert endpoint["precision"] == 0.0
    assert endpoint["recall"] == 0.0
    assert endpoint["accuracy"] == pytest.approx(3 / 5)
    assert endpoint["abstention_rate"] == pytest.approx(0.4)
    assert endpoint["supported_in_gold"] == 5
    assert endpoint["gold_contains_unsupported_cases"] is False


def test_label_space_includes_the_abstention_sentinel() -> None:
    space = label_space()
    assert len(space) == 16
    assert NONE_OF_THE_ABOVE in space
    assert space[-1] == NONE_OF_THE_ABOVE
