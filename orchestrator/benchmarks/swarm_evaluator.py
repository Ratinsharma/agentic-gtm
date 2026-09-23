"""Swarm output quality evaluator.

Single source of truth for scoring GTM swarm output quality.

The base scorer is a deterministic rubric (no LLM call required): five
dimensions are each scored 1-5 from heuristic signals — expected GTM section
coverage, markdown structure (headers / tables / lists), specificity markers
(numbers, citations, URLs), actionability cues (imperative verbs, step
markers, CTAs), and compliance red flags (unverifiable absolute claims,
harmful content). Output length is used only as a tie-breaker near verdict
boundaries, never as a primary signal.

An optional judge callable (e.g. a future LLM-based judge) may be supplied at
construction or per-call: per-dimension scores it returns override the
heuristic rubric, clamped to 1-5. If the judge raises or returns an unusable
value, the heuristic scores are kept.
"""
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Callable, Union

Judge = Callable[[str], dict[str, float]]


class SwarmEvaluator:
    """Evaluate swarm GTM output quality on 5 dimensions (1-5 each).

    Verdict bands: APPROVED (average >= 4.0), RETURN (3.0 <= average < 4.0),
    REJECT (average < 3.0).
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
    TIE_BREAK_WINDOW = 0.25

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

    def __init__(self, output_dir: str | None = None, judge: Judge | None = None):
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.judge = judge
        self.scores: list[dict] = []

    def evaluate(
        self,
        run_id: str,
        gtm_output: Union[str, dict],
        judge: Judge | None = None,
    ) -> dict:
        """Score a single swarm run.

        ``gtm_output`` may be the raw GTM text or the translator result dict
        (its ``findings`` text is used when present). ``judge`` overrides the
        constructor judge for this call.
        """
        text = self._extract_text(gtm_output)
        scores = self._score_dimensions(text)
        judge_used = self._apply_judge(
            text, scores, judge if judge is not None else self.judge
        )

        average = sum(scores.values()) / len(scores)
        average = self._apply_length_tie_break(text, average)
        average = round(min(5.0, max(1.0, average)), 2)

        result = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "scores": scores,
            "average": average,
            "verdict": self._verdict_for(average),
            "judge_used": judge_used,
        }
        self.scores.append(result)
        return result

    def get_summary(self) -> dict:
        """Get summary statistics across evaluated runs."""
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
            "best_run": max(self.scores, key=lambda x: x["average"]),
            "worst_run": min(self.scores, key=lambda x: x["average"]),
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
        if not callable(judge):
            return False
        try:
            judge_scores = judge(text)
        except Exception:
            return False
        if not isinstance(judge_scores, dict):
            return False
        for dim, value in judge_scores.items():
            if dim in scores and isinstance(value, (int, float)):
                scores[dim] = min(5.0, max(1.0, float(value)))
        return True

    def _apply_length_tie_break(self, text: str, average: float) -> float:
        """Nudge the average only when it sits within 0.25 of a boundary."""
        length = len(text.strip())
        if length < 300:
            adjustment = -0.25
        elif length < 1000:
            adjustment = -0.10
        elif length > 5000:
            adjustment = 0.10
        else:
            return average
        for boundary in (self.RETURN_THRESHOLD, self.APPROVED_THRESHOLD):
            if abs(average - boundary) <= self.TIE_BREAK_WINDOW:
                return max(1.0, min(5.0, average + adjustment))
        return average
