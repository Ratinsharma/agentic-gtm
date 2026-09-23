"""Unit tests for orchestrator.benchmarks.swarm_evaluator (rubric-based scorer)."""
import pytest

from orchestrator.benchmarks.swarm_evaluator import SwarmEvaluator


def _rich_output(target_chars: int = 5000) -> str:
    lines = [
        "# Sales Playbook",
        "",
        "| Stage | Action | Owner | Metric |",
        "| --- | --- | --- | --- |",
    ]
    index = 1
    while sum(len(line) + 1 for line in lines) < target_chars:
        lines.append(
            f"| Stage {index} | Target segment {index} | Owner {index} | {index * 3}% conversion |"
        )
        index += 1
    lines += [
        "",
        "## ICP Definition",
        "Primary ICP: compliance teams at Series B fintech companies.",
        "",
        "## Value Proposition",
        "- Cut audit preparation time by 40% based on pilot data",
        "- Deploy in under 14 days with zero production downtime",
        "",
        "## Objection Handling",
        "1. Too expensive -> ROI framework shows 6-month payback",
        "2. Security risk -> SOC 2 Type II attestation",
        "",
        "## Competitive Positioning",
        "Versus LegacyCorp: 3x faster deployment and 2x broader coverage.",
        "",
        "## ROI Framework",
        "120,000 annual savings per account; payback within 6 months.",
        "",
        "## Content Angles",
        "- Next steps: launch a quarterly benchmark webinar series",
        "- Publish the readiness report and start interviews",
        "",
        "## MEDDICC Integration",
        "Metrics: 40% time savings. Decision criteria: compliance certification.",
        "Disclaimer: projections are based on pilot data; actual results may vary.",
    ]
    return "\n".join(lines)


_MID_TEXT = (
    "# GTM Summary\n"
    "\n"
    "## ICP Definition\n"
    "Compliance teams at mid-market fintech companies evaluating automation platforms.\n"
    "\n"
    "## Value Proposition\n"
    "Our solution reduces manual evidence collection and deploys alongside existing tooling.\n"
    "\n"
    "## Sales Playbook\n"
    "- Target accounts in regulated fintech verticals\n"
    "- Run tailored demos with compliance leads\n"
    "- Track pilot adoption through weekly checkpoints\n"
    "\n"
    "## ROI Framework\n"
    "Pilot data shows meaningful savings per account within months.\n"
)


def test_tiny_output_is_rejected():
    evaluator = SwarmEvaluator()
    text = (
        "Buy our compliance tool. It is great. "
        "Contact sales today for a demo and pricing info."
    )
    assert len(text) < 150
    result = evaluator.evaluate("run-1", text)
    assert result["verdict"] == "REJECT"
    assert result["average"] < 3.0
    assert set(result["scores"]) == set(SwarmEvaluator.DIMENSIONS)
    assert result["judge_used"] is False


def test_rich_structured_output_is_approved():
    evaluator = SwarmEvaluator()
    output = _rich_output()
    assert len(output) >= 5000
    result = evaluator.evaluate("run-1", output)
    assert result["verdict"] == "APPROVED"
    assert result["average"] >= 4.0


def test_mid_quality_output_is_returned():
    evaluator = SwarmEvaluator()
    result = evaluator.evaluate("run-1", _MID_TEXT)
    assert result["verdict"] == "RETURN"
    assert 3.0 <= result["average"] < 4.0


def test_accepts_translator_result_dict():
    evaluator = SwarmEvaluator()
    from_findings = evaluator.evaluate(
        "run-1", {"agent": "GTM Translator", "findings": _MID_TEXT}
    )
    assert from_findings["verdict"] == "RETURN"

    without_findings = evaluator.evaluate("run-2", {"agent": "GTM Translator"})
    assert without_findings["verdict"] == "REJECT"


def test_scoring_is_deterministic():
    evaluator = SwarmEvaluator()
    first = evaluator.evaluate("run-1", _MID_TEXT)
    second = evaluator.evaluate("run-2", _MID_TEXT)
    assert first["scores"] == second["scores"]
    assert first["average"] == second["average"]
    assert first["verdict"] == second["verdict"]


def test_judge_overrides_heuristic_scores():
    evaluator = SwarmEvaluator()

    def judge(text: str) -> dict:
        return {"structure": 1.0, "specificity": 1.0}

    result = evaluator.evaluate("run-1", _rich_output(), judge=judge)
    assert result["judge_used"] is True
    assert result["scores"]["structure"] == 1.0
    assert result["scores"]["specificity"] == 1.0
    assert result["verdict"] == "RETURN"
    assert 3.0 <= result["average"] < 4.0


def test_judge_scores_are_clamped():
    evaluator = SwarmEvaluator()
    result = evaluator.evaluate(
        "run-1",
        "tiny",
        judge=lambda text: {"compliance": 99.0, "structure": -5.0},
    )
    assert result["scores"]["compliance"] == 5.0
    assert result["scores"]["structure"] == 1.0


def test_judge_failure_falls_back_to_heuristic():
    def boom(text: str) -> dict:
        raise RuntimeError("judge down")

    judged = SwarmEvaluator(judge=boom)
    fallback = SwarmEvaluator()
    expected = fallback.evaluate("run-1", _rich_output())
    result = judged.evaluate("run-1", _rich_output())
    assert result["judge_used"] is False
    assert result["scores"] == expected["scores"]
    assert result["average"] == expected["average"]
    assert result["verdict"] == expected["verdict"]


def test_judge_returning_non_dict_is_ignored():
    evaluator = SwarmEvaluator(judge=lambda text: "not a dict")
    result = evaluator.evaluate("run-1", "tiny")
    assert result["judge_used"] is False
    assert result["verdict"] == "REJECT"


def test_verdict_thresholds_exact_boundaries():
    evaluator = SwarmEvaluator()
    approved = evaluator.evaluate(
        "run-1", _rich_output(), judge=lambda t: {d: 4.0 for d in SwarmEvaluator.DIMENSIONS}
    )
    assert approved["verdict"] == "APPROVED"

    returned = evaluator.evaluate(
        "run-2", _rich_output(), judge=lambda t: {d: 3.0 for d in SwarmEvaluator.DIMENSIONS}
    )
    assert returned["verdict"] == "RETURN"


def test_length_tie_break_applies_only_near_boundaries():
    long_eval = SwarmEvaluator()
    long_result = long_eval.evaluate(
        "run-long",
        _rich_output(),
        judge=lambda t: {d: 2.95 for d in SwarmEvaluator.DIMENSIONS},
    )
    assert long_result["verdict"] == "RETURN"

    short_eval = SwarmEvaluator()
    short_result = short_eval.evaluate(
        "run-short",
        "short text " * 10,
        judge=lambda t: {d: 3.1 for d in SwarmEvaluator.DIMENSIONS},
    )
    assert short_result["verdict"] == "REJECT"


def test_compliance_red_flags_reduce_score():
    evaluator = SwarmEvaluator()
    clean = evaluator.evaluate("run-1", _MID_TEXT)
    flagged = evaluator.evaluate("run-2", _MID_TEXT + " Guaranteed ROI for every buyer.")
    assert flagged["scores"]["compliance"] < clean["scores"]["compliance"]
    assert flagged["verdict"] == "REJECT"


def test_get_summary_aggregates_runs():
    evaluator = SwarmEvaluator()
    assert evaluator.get_summary() == {"runs": 0}
    evaluator.evaluate("run-1", _rich_output())
    evaluator.evaluate("run-2", "tiny")
    summary = evaluator.get_summary()
    assert summary["runs"] == 2
    assert 0.0 <= summary["approval_rate"] <= 1.0
    assert summary["best_run"]["run_id"] == "run-1"
    assert summary["worst_run"]["run_id"] == "run-2"


@pytest.mark.parametrize(
    "average,verdict",
    [(4.0, "APPROVED"), (4.5, "APPROVED"), (3.99, "RETURN"), (3.0, "RETURN"),
     (2.99, "REJECT"), (1.0, "REJECT")],
)
def test_verdict_for_bands(average, verdict):
    evaluator = SwarmEvaluator()
    assert evaluator._verdict_for(average) == verdict
