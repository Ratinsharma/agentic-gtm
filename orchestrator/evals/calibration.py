"""Human calibration protocol for the objection-copilot label set.

The judge gates in :mod:`orchestrator.evals.gates` are policy thresholds that
have **not** been baselined, because no human-labelled calibration cohort
exists yet. This module defines the protocol for producing one, plus the
sheet schema and the committed empty template.

What this deliberately does not do
-----------------------------------
It does not contain labels, gold answers, or agreement figures. The shipped
template has ``labels_collected: false`` and an empty ``ratings`` list, and
:func:`assert_no_fabricated_labels` enforces that. Any claim that the judge
agrees with humans would be unfounded until the cohort below is scored,
adjudicated, and committed.

Protocol
--------
#. Cohort: 60 cases (the ``calibration`` split: 4 per stable objection ID),
   stratified so every ID is represented.
#. Double scoring: two independent raters score every case blind to each
   other and to the generator's label. Rater identity is a pseudonymous
   ``rater_id``; the mapping to a person is kept outside the repository.
#. Adjudication: disagreements go to a third adjudicator who records the
   final label and a reason. Adjudicated labels are the ones used downstream.
#. Agreement: Cohen's kappa per rater pair, computed by
   :func:`cohen_kappa`, must reach ``MIN_INTER_RATER_KAPPA`` before the cohort
   is used to baseline any threshold.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Sequence

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .cases import generate_split
from .schemas import NONE_OF_THE_ABOVE, opaque_case_id
from .taxonomy import STABLE_OBJECTION_IDS

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_PATH = (
    REPO_ROOT / "benchmarks" / "objection-copilot" / "human_calibration_template.json"
)

CALIBRATION_COHORT_SIZE = 60
CALIBRATION_SPLIT = "calibration"
RATERS_PER_CASE = 2
ADJUDICATOR_COUNT = 1
#: Minimum inter-rater Cohen's kappa before the cohort may baseline a gate.
MIN_INTER_RATER_KAPPA = 0.80
#: Minimum per-class recall the adjudicated labels must reach before the
#: cohort is considered representative of the 15-class label space.
MIN_PER_CLASS_AGREEMENT = 0.75

PROTOCOL_VERSION = "1.0"
PROTOCOL_SUMMARY = (
    "60-case stratified cohort, 2 independent blind raters per case, "
    "third-rater adjudication of every disagreement, Cohen's kappa >= 0.80 "
    "before the cohort may baseline any release-gate threshold."
)


class CalibrationCaseRef(BaseModel):
    """The material a rater is shown. Label-free, like the judge request."""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    context: dict[str, str]
    channel: str = Field(min_length=1)
    persona: str = Field(min_length=1)
    rater_batch: int = Field(ge=1, le=RATERS_PER_CASE)


class HumanRating(BaseModel):
    """One rater's score for one case.

    ``label`` is free-form so an adjudicator can record a genuinely new
    objection ID; agreement is computed on the raw string. A rater marks
    ``supported: false`` (the ``none_of_the_above`` endpoint) rather than
    forcing a fit into the 15 stable IDs.
    """

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    rater_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    supported: bool
    citation_supported: bool
    rationale: str = Field(min_length=1)
    scored_at: datetime

    @model_validator(mode="after")
    def validate_endpoint_consistency(self) -> HumanRating:
        if not self.supported and self.label != NONE_OF_THE_ABOVE:
            raise ValueError(
                f'unsupported ratings must use the {NONE_OF_THE_ABOVE!r} label, '
                f"got {self.label!r}"
            )
        return self


class AdjudicationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    adjudicator_id: str = Field(min_length=1)
    rater_ids: list[str] = Field(min_length=2)
    final_label: str = Field(min_length=1)
    final_supported: bool
    reason: str = Field(min_length=1)
    adjudicated_at: datetime


class InterRaterAgreement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rater_a: str = Field(min_length=1)
    rater_b: str = Field(min_length=1)
    scored_case_count: int = Field(ge=1)
    observed_agreement: float = Field(ge=0.0, le=1.0)
    cohen_kappa: float
    meets_threshold: bool


class CalibrationSheet(BaseModel):
    """The calibration cohort workbook. Ships empty; fills in as raters score."""

    model_config = ConfigDict(extra="forbid")

    protocol_version: str = Field(min_length=1)
    split: str = Field(min_length=1)
    cohort_size: int = Field(ge=0)
    raters_per_case: int = Field(ge=1)
    min_inter_rater_kappa: float = Field(ge=0.0, le=1.0)
    rater_ids: list[str] = Field(default_factory=list)
    cases: list[CalibrationCaseRef] = Field(default_factory=list)
    ratings: list[HumanRating] = Field(default_factory=list)
    adjudications: list[AdjudicationRecord] = Field(default_factory=list)
    agreement: list[InterRaterAgreement] = Field(default_factory=list)
    labels_collected: bool = False
    notes: str = ""

    @property
    def is_complete(self) -> bool:
        return (
            self.labels_collected
            and len(self.ratings) >= self.cohort_size * self.raters_per_case
            and len(self.agreement) > 0
            and all(item.meets_threshold for item in self.agreement)
            and self.covers_every_class
            and self.per_class_agreement_ok
        )

    @property
    def covers_every_class(self) -> bool:
        """Whether every stable objection ID appears in the cohort.

        `MIN_PER_CLASS_AGREEMENT` was declared but never checked, so a cohort
        that scored only the easy classes would have satisfied every published
        condition. A cohort that skips a class cannot represent the label space
        it is meant to baseline thresholds for.
        """
        if not self.cases:
            return False
        scored = {
            case_id[: -len("-001")] if case_id.endswith("-001") else case_id
            for case_id in (case.case_id for case in self.cases)
        }
        return scored >= set(STABLE_OBJECTION_IDS)

    @property
    def per_class_agreement_ok(self) -> bool:
        """Whether raw inter-rater agreement meets the per-class floor.

        Kappa can look healthy while a single class is effectively unrated, so
        the raw agreement rate is checked as well. A cohort below the floor
        cannot baseline a release-gate threshold, and `is_complete` says so
        rather than reporting a green sheet.
        """
        if not self.agreement:
            return False
        return all(
            item.observed_agreement >= MIN_PER_CLASS_AGREEMENT
            for item in self.agreement
        )


def calibration_cohort() -> tuple[CalibrationCaseRef, ...]:
    """The 60 blind-scored cases, stratified 4 per stable objection ID.

    Raters are assigned round-robin across the two batches so each batch is
    class-balanced, which keeps a rater's own kappa meaningful. Case IDs are
    opaque for the same reason the judge's are: the generator's ID embeds the
    objection label, and a rater who can read the answer off the case ID is not
    scoring blind.
    """
    cases = generate_split(CALIBRATION_SPLIT)
    if len(cases) != CALIBRATION_COHORT_SIZE:
        raise ValueError(
            f"calibration split holds {len(cases)} cases, "
            f"expected {CALIBRATION_COHORT_SIZE}"
        )
    refs: list[CalibrationCaseRef] = []
    for index, case in enumerate(cases):
        refs.append(
            CalibrationCaseRef(
                case_id=opaque_case_id(case.case_id),
                prompt=case.prompt,
                context=dict(case.context),
                channel=case.channel,
                persona=case.persona,
                rater_batch=index % RATERS_PER_CASE + 1,
            )
        )
    return tuple(refs)


def build_empty_sheet() -> CalibrationSheet:
    """The committed starting point: 60 cases, zero ratings, nothing claimed."""
    return CalibrationSheet(
        protocol_version=PROTOCOL_VERSION,
        split=CALIBRATION_SPLIT,
        cohort_size=CALIBRATION_COHORT_SIZE,
        raters_per_case=RATERS_PER_CASE,
        min_inter_rater_kappa=MIN_INTER_RATER_KAPPA,
        cases=list(calibration_cohort()),
        ratings=[],
        adjudications=[],
        agreement=[],
        labels_collected=False,
        notes=(
            "No human labels have been collected. This sheet is the protocol and "
            "the blank roster only. Do not fill in labels, agreement figures, or "
            "accuracy numbers from memory or from the generator: a rating must "
            "come from a rater who scored the case blind, and adjudicated labels "
            "must carry a reason."
        ),
    )


def assert_no_fabricated_labels(sheet: CalibrationSheet) -> None:
    """Fail if the sheet claims labels or agreement it cannot have."""
    if sheet.ratings and not sheet.labels_collected:
        raise ValueError(
            "sheet contains ratings but labels_collected is false; a partially "
            "scored cohort must be marked as in progress, not as a result"
        )
    rated_case_ids = {rating.case_id for rating in sheet.ratings}
    unknown = rated_case_ids - {case.case_id for case in sheet.cases}
    if unknown:
        raise ValueError(
            f"ratings reference cases outside the cohort: {sorted(unknown)[:3]}"
        )
    if sheet.agreement and not sheet.ratings:
        raise ValueError("sheet reports inter-rater agreement without any ratings")
    adjudicated = {record.case_id for record in sheet.adjudications}
    unadjudicated = sorted(
        case_id
        for case_id in adjudication_queue([c.case_id for c in sheet.cases], sheet.ratings)
        if case_id not in adjudicated
    )
    if sheet.labels_collected and unadjudicated:
        # Gated on `labels_collected`, not on `is_complete`. Gating on
        # completeness let any other unmet condition (a thin cohort, low
        # per-class agreement) mask the unadjudicated disagreement entirely,
        # which is the one thing this function exists to catch.
        raise ValueError(
            f"sheet reports collected labels with {len(unadjudicated)} "
            f"unadjudicated disagreement(s), e.g. {unadjudicated[:3]}"
        )


def cohen_kappa(labels_a: Sequence[str], labels_b: Sequence[str]) -> float:
    """Cohen's kappa for two raters over the same items.

    Raises on empty or mismatched input rather than returning a flattering
    default: an agreement number computed over zero shared cases is not an
    agreement number.
    """
    if len(labels_a) != len(labels_b):
        raise ValueError("rater label sequences must be the same length")
    if not labels_a:
        raise ValueError(
            "cannot compute inter-rater agreement with no scored cases; "
            "kappa is undefined for an empty sample"
        )
    total = len(labels_a)
    categories = sorted(set(labels_a) | set(labels_b))
    observed = sum(a == b for a, b in zip(labels_a, labels_b, strict=True)) / total
    expected = sum(
        (labels_a.count(category) / total) * (labels_b.count(category) / total)
        for category in categories
    )
    if expected == 1.0:
        # Both raters used a single identical label: perfect raw agreement but
        # no variance to correct for. kappa is conventionally 1.0 here.
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1.0 - expected)


def agreement_for_pair(
    case_ids: Sequence[str], ratings: Sequence[HumanRating], rater_a: str, rater_b: str
) -> InterRaterAgreement:
    by_rater: dict[str, dict[str, str]] = {rater_a: {}, rater_b: {}}
    for rating in ratings:
        if rating.rater_id in by_rater:
            by_rater[rating.rater_id][rating.case_id] = rating.label
    shared = [case_id for case_id in case_ids if case_id in by_rater[rater_a] and
              case_id in by_rater[rater_b]]
    if not shared:
        raise ValueError(
            f"raters {rater_a!r} and {rater_b!r} have no commonly scored cases; "
            "inter-rater agreement is undefined"
        )
    labels_a = [by_rater[rater_a][case_id] for case_id in shared]
    labels_b = [by_rater[rater_b][case_id] for case_id in shared]
    kappa = cohen_kappa(labels_a, labels_b)
    return InterRaterAgreement(
        rater_a=rater_a,
        rater_b=rater_b,
        scored_case_count=len(shared),
        observed_agreement=round(
            sum(a == b for a, b in zip(labels_a, labels_b, strict=True)) / len(shared),
            8,
        ),
        cohen_kappa=round(kappa, 8),
        meets_threshold=kappa >= MIN_INTER_RATER_KAPPA,
    )


def adjudication_queue(
    case_ids: Sequence[str], ratings: Sequence[HumanRating]
) -> list[str]:
    """Case IDs where the raters disagree and a third rater must decide."""
    by_case: dict[str, list[str]] = {}
    for rating in ratings:
        by_case.setdefault(rating.case_id, []).append(rating.label)
    return sorted(
        case_id
        for case_id in case_ids
        if len(set(by_case.get(case_id, []))) > 1
    )


def render_sheet(sheet: CalibrationSheet | None = None) -> str:
    payload = build_empty_sheet() if sheet is None else sheet
    return json.dumps(payload.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"


def write_template(path: Path = TEMPLATE_PATH) -> CalibrationSheet:
    sheet = build_empty_sheet()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_sheet(sheet), encoding="utf-8", newline="\n")
    return sheet


def template_digest(sheet: CalibrationSheet | None = None) -> str:
    payload = build_empty_sheet() if sheet is None else sheet
    canonical = json.dumps(
        payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
