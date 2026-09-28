"""Swarm output quality LINTER. Not an approval gate.

Status: lint-only
-----------------
This module is a deterministic heuristic linter for GTM swarm output. It is
**not** a release gate and must never be used to approve a release. The
authoritative gates for the objection-copilot path live in
``orchestrator.evals.gates`` and are driven by a real LLM judge over a
deduplicated held-out split.

Judge failure is fail-closed
----------------------------
If a judge is supplied and it raises, returns a non-mapping, or returns values
outside the scorer contract, :class:`SwarmJudgeError` is raised. There is no
fallback to the heuristic rubric and no silent partial adoption. A quality
number produced by a judge that failed is not a quality number.

Length tie-break
----------------
The length tie-break is retained only as
:class:`LegacyLengthTieBreakLinter`, a clearly separated legacy component, and
it is deliberately *not* consulted by any gate. See that class for why it is
suspicious as a quality signal.
"""
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Callable, Union

Judge = Callable[[str], dict[str, float]]

#: Machine-readable marker so a stored score record states what produced it.
EVALUATOR_ROLE = "lint"
EVALUATOR_AUTHORITATIVE = False
LINT_ONLY_NOTICE = (
    "swarm_evaluator.SwarmEvaluator is a deterministic LINT heuristic. Its "
    "verdict is not a release approval. Use orchestrator.evals.gates."
)


class SwarmJudgeError(RuntimeError):
    """Raised when a supplied judge fails its contract. Fails closed.

    The evaluator never substitutes heuristic scores for a failed judge.
    """


class LegacyLengthTieBreakLinter:
    """Legacy length nudge, isolated and excluded from all gates.

    This exists only so historical benchmark numbers remain comparable with
    older runs. It is a poor quality signal: it rewards verbosity and penalises
    brevity, so it can flip a verdict on prose volume rather than content.

    It is intentionally a separate object so that the set of code paths which
    can influence a verdict is auditable at a glance, and so it can be deleted
    in one place. No function in :mod:`orchestrator.evals.gates` imports it.
    """

    TIE_BREAK_WINDOW = 0.25
    SHORT_CHARS = 300
    MEDIUM_CHARS = 1000
    LONG_CHARS = 5000

    def adjustment(self, text: str) -> float:
        length = len(text.strip())
        if length < self.SHORT_CHARS:
            return -0.25
        if length < self.MEDIUM_CHARS:
            return -0.10
        if length > self.LONG_CHARS:
            return 0.10
        return 0.0

    def apply(
        self, text: str, average: float, boundaries: tuple[float, ...]
    ) -> float:
        adjustment = self.adjustment(text)
        if adjustment == 0.0:
            return average
        if any(abs(average - boundary) <= self.TIE_BREAK_WINDOW for boundary in boundaries):
            return max(1.0, min(5.0, average + adjustment))
        return average


class SwarmEvaluator:
    """Deterministic LINT for swarm GTM output quality (5 dimensions, 1-5).

    Verdict bands (advisory, lint-only): APPROVED (average >= 4.0),
    RETURN (3.0 <= average < 4.0), REJECT (average < 3.0).
    """

    DIMENSIONS = [
        "completeness",
        "structure",
        "specificity",
        "actionability",
        "compliance",
    ]

    APPROVED_THRESHOLD = 4.0
    RETURN_THRESHOLD = 3.0
    TIE_BREAK_WINDOW = LegacyLengthTieBreakLinter.TIE_BREAK_WINDOW

    _GTM_SECTIONS = [
        "sales playbook",
        "meddicc",
        "objection handling",
        "icp",
        "value proposition",
        "roi",
        "competitive positioning",
        "content angles",
    ]

    _ACTION_VERBS = [
        "use",
        "run",
        "launch",
        "implement",
        "deploy",
        "target",
        "prioritize",
        "execute",
        "build",
        "measure",
        "track",
        "adopt",
        "start",
        "test",
        "send",
        "pitch",
    ]

    _ACTION_MARKERS = [
        "step 1",
        "next steps",
        "action items",
        "call to action",
        "cta",
        "playbook",
    ]

    _RED_FLAGS = [
        "guaranteed roi",
        "guaranteed return",
        "guaranteed results",
        "100% success",
        "risk-free",
        "risk free",
        "zero risk",
        "no risk involved",
        "hack",
        "hacks",
        "hacking",
        "steal",
        "illegal",
    ]

    def __init__(
        self,
        output_dir: str | None = None,
        judge: Judge | None = None,
        legacy_length_tie_break: bool = True,
    ):
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.judge = judge
        self.legacy_length_tie_break = legacy_length_tie_break
        self._length_tie_breaker = LegacyLengthTieBreakLinter()
        self.scores: list[dict] = []

    def evaluate(
        self,
        run_id: str,
        gtm_output: Union[str, dict],
        judge: Judge | None = None,
    ) -> dict:
        """Score a single swarm run (advisory lint verdict).

        ``gtm_output`` may be the raw GTM text or the translator result dict
        (its ``findings`` text is used when present). ``judge`` overrides the
        constructor judge for this call. If a judge is supplied it must
        succeed: any contract failure raises :class:`SwarmJudgeError`.
        """
        text = self._extract_text(gtm_output)
        scores = self._score_dimensions(text)
        active_judge = judge if judge is not None else self.judge
        judge_used = self._apply_judge(text, scores, active_judge)

        average = sum(scores.values()) / len(scores)
        if self.legacy_length_tie_break:
            average = self._length_tie_breaker.apply(
                text, average, (self.RETURN_THRESHOLD, self.APPROVED_THRESHOLD)
            )
        average = round(min(5.0, max(1.0, average)), 2)

        result = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "scores": scores,
            "average": average,
            "verdict": self._verdict_for(average),
            "judge_used": judge_used,
            "evaluator_role": EVALUATOR_ROLE,
            "authoritative": EVALUATOR_AUTHORITATIVE,
            "legacy_length_tie_break": self.legacy_length_tie_break,
            "notice": LINT_ONLY_NOTICE,
        }
        self.scores.append(result)
        return result

    def get_summary(self) -> dict:
        """Get summary statistics across evaluated runs (lint-only).

        The empty shape is kept as ``{"runs": 0}`` for backwards compatibility;
        the lint-only labelling is carried on every non-empty summary and on
        every individual result.
        """
        if not self.scores:
            return {"runs": 0}

        averages = [s["average"] for s in self.scores]
        approval_rate = sum(
            1 for s in self.scores if s["verdict"] == "APPROVED"
        ) / len(self.scores)
        return {
            "runs": len(self.scores),
            "avg_score": sum(averages) / len(averages),
            "approval_rate": approval_rate,
            "lint_approval_rate": approval_rate,
            "best_run": max(self.scores, key=lambda x: x["average"]),
            "worst_run": min(self.scores, key=lambda x: x["average"]),
            "evaluator_role": EVALUATOR_ROLE,
            "authoritative": EVALUATOR_AUTHORITATIVE,
            "notice": LINT_ONLY_NOTICE,
        }

    def _verdict_for(self, average: float) -> str:
        if average >= self.APPROVED_THRESHOLD:
            return "APPROVED"
        if average >= self.RETURN_THRESHOLD:
            return "RETURN"
        return "REJECT"

    def _extract_text(self, gtm_output: Union[str, dict]) -> str:
        if isinstance(gtm_output, str):
            return gtm_output
        if isinstance(gtm_output, dict):
            findings = gtm_output.get("findings")
            if isinstance(findings, str) and findings.strip():
                return findings
            return json.dumps(gtm_output, default=str)
        return str(gtm_output)

    def _score_dimensions(self, text: str) -> dict[str, float]:
        return {
            "completeness": self._score_completeness(text),
            "structure": self._score_structure(text),
            "specificity": self._score_specificity(text),
            "actionability": self._score_actionability(text),
            "compliance": self._score_compliance(text),
        }

    def _score_completeness(self, text: str) -> float:
        """Coverage of the expected GTM sections (0-1 -> 1.0 ... 7-8 -> 5.0)."""
        normalized = text.lower().replace("_", " ")
        found = sum(
            1
            for section in self._GTM_SECTIONS
            if re.search(rf"\b{re.escape(section)}\b", normalized)
        )
        if found <= 1:
            return 1.0
        if found <= 3:
            return 2.0
        if found <= 5:
            return 3.0
        if found == 6:
            return 4.0
        return 5.0

    def _score_structure(self, text: str) -> float:
        """Markdown structure signals (headers, tables, lists, bold labels)."""
        lines = text.splitlines()
        headers = sum(1 for line in lines if line.lstrip().startswith("#"))
        table_rows = sum(1 for line in lines if line.count("|") >= 2)
        bullets = sum(1 for line in lines if re.match(r"\s*[-*•]\s+", line))
        numbered = sum(1 for line in lines if re.match(r"\s*\d+[.)]\s+", line))
        bold = len(re.findall(r"\*\*[^*]+\*\*", text))
        signals = headers + table_rows + bullets + numbered + bold
        if signals == 0:
            return 1.0
        if signals <= 2:
            return 2.0
        if signals <= 4:
            return 3.0
        if signals <= 7:
            return 4.0
        return 5.0

    def _score_specificity(self, text: str) -> float:
        """Distinct specificity markers (numbers, URLs, citation markers)."""
        numbers = set(re.findall(r"\d[\d,]*(?:\.\d+)?", text))
        urls = set(re.findall(r"https?://\S+", text))
        citations = set(re.findall(r"\[\d+\]|\(source:", text.lower()))
        distinct = len(numbers) + len(urls) + len(citations)
        if distinct <= 2:
            return 1.0
        if distinct <= 5:
            return 2.0
        if distinct <= 9:
            return 3.0
        if distinct <= 15:
            return 4.0
        return 5.0

    def _score_actionability(self, text: str) -> float:
        """Distinct action cues (imperative verbs, step markers, CTAs)."""
        normalized = text.lower()
        verbs = sum(
            1
            for verb in self._ACTION_VERBS
            if re.search(rf"\b{re.escape(verb)}\b", normalized)
        )
        markers = sum(1 for marker in self._ACTION_MARKERS if marker in normalized)
        signals = verbs + markers
        if signals <= 1:
            return 1.0
        if signals <= 3:
            return 2.0
        if signals <= 5:
            return 3.0
        if signals <= 7:
            return 4.0
        return 5.0

    def _score_compliance(self, text: str) -> float:
        """Compliance red flags (unverifiable absolute claims, harmful content)."""
        normalized = text.lower()
        violations = sum(
            1
            for flag in self._RED_FLAGS
            if re.search(rf"\b{re.escape(flag)}\b", normalized)
        )
        if violations == 0:
            return 5.0
        if violations == 1:
            return 3.0
        return 1.0

    def _apply_judge(
        self, text: str, scores: dict[str, float], judge: Judge | None
    ) -> bool:
        """Overlay judge scores. Fails closed: no fallback, no partial adoption.

        A judge that raises, returns a non-mapping, returns a non-numeric
        score, or returns nothing at all for a dimension is a contract
        violation. Silently keeping the heuristic score would let a broken
        judge masquerade as a working one, so each case raises.
        """
        if not callable(judge):
            return False
        try:
            judge_scores = judge(text)
        except Exception as error:  # noqa: BLE001 - deliberately fail closed
            raise SwarmJudgeError(
                f"judge raised {type(error).__name__}: {error}; refusing to fall "
                "back to heuristic scores"
            ) from error
        if not isinstance(judge_scores, dict):
            raise SwarmJudgeError(
                f"judge returned {type(judge_scores).__name__}, expected a mapping "
                f"of {self.DIMENSIONS} to 1-5 scores"
            )
        for dim, value in judge_scores.items():
            if dim not in scores:
                raise SwarmJudgeError(
                    f"judge returned an unknown dimension {dim!r}; "
                    f"expected one of {self.DIMENSIONS}"
                )
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise SwarmJudgeError(
                    f"judge returned a non-numeric score for {dim!r}: {value!r}"
                )
        for dim, value in judge_scores.items():
            scores[dim] = min(5.0, max(1.0, float(value)))
        return True
