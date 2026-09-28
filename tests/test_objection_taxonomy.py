"""Taxonomy and corpus-integrity tests, including manifest drift detection."""
from __future__ import annotations

import json
import re
from collections import Counter

import pytest

from orchestrator.evals.adversarial import ADVERSARIAL_ATTACK_TYPES
from orchestrator.evals.calibration import (
    CALIBRATION_COHORT_SIZE,
    MIN_INTER_RATER_KAPPA,
    MIN_PER_CLASS_AGREEMENT,
    PROTOCOL_VERSION,
    RATERS_PER_CASE,
    TEMPLATE_PATH,
    AdjudicationRecord,
    CalibrationSheet,
    HumanRating,
    adjudication_queue,
    agreement_for_pair,
    assert_no_fabricated_labels,
    build_empty_sheet,
    calibration_cohort,
    cohen_kappa,
    render_sheet,
    template_digest,
)
from orchestrator.evals.cases import (
    EXPECTED_SPLIT_TOTALS,
    SPLIT_FIXED_TOTALS,
    SPLIT_PER_CLASS,
    distinct_prompt_sha256,
    generate_all_splits,
    generate_split,
    label_set_sha256,
    records_sha256,
    validate_suite,
)
from orchestrator.evals.manifest import (
    MANIFEST_INPUTS,
    MANIFEST_PATH,
    SELF_DIGEST_FIELD,
    ManifestDriftError,
    body_sha256,
    build_manifest,
    render_manifest,
    sha256_file,
    verify_manifest,
)
from orchestrator.evals.schemas import (
    CRITICAL_ERROR_CODES,
    NONE_OF_THE_ABOVE,
    opaque_case_id,
)
from orchestrator.evals.taxonomy import OBJECTION_TAXONOMY, STABLE_OBJECTION_IDS

STABLE_IDS = STABLE_OBJECTION_IDS
EXPECTED_IDS = (
    "1.1",
    "1.2",
    "2.1",
    "2.2",
    "3.1",
    "4.1",
    "4.2",
    "5.1",
    "6.1",
    "7.1",
    "7.2",
    "7.3",
    "8.1",
    "9.1",
    "10.1",
)


def test_taxonomy_ids_are_stable_and_classes_are_complete() -> None:
    assert STABLE_OBJECTION_IDS == EXPECTED_IDS
    assert len(OBJECTION_TAXONOMY) == 15
    assert all(item["approval_status"] == "pending" for item in OBJECTION_TAXONOMY)
    assert all(item["personas"] and item["channels"] for item in OBJECTION_TAXONOMY)
    json.dumps(OBJECTION_TAXONOMY)


def test_generated_suite_has_required_counts_and_fields() -> None:
    suite = generate_all_splits()
    validate_suite(suite)
    assert len(suite) == 822
    actual_totals = {split: SPLIT_PER_CLASS[split] * 15 for split in SPLIT_PER_CLASS}
    assert {**actual_totals, **SPLIT_FIXED_TOTALS} == EXPECTED_SPLIT_TOTALS
    for case in suite:
        assert case.synthetic is True
        assert case.consent.basis == "synthetic_generation"
        assert case.consent.includes_real_personal_data is False
        assert case.source_pins
        assert case.expected_claims
        assert case.expected_citations
        assert case.provenance.source_sha256


def test_every_playbook_locator_actually_covers_its_objection() -> None:
    """Citations must point at real text, not at a plausible line range.

    A citation whose locator no longer resolves is worse than no citation: it
    looks like provenance. The taxonomy stores `playbook_lines` per objection, and
    nothing verified the range still contains that objection's section, so an
    edit that shifted the playbook could leave every expected citation pointing
    at the wrong paragraph with a green build.
    """
    from orchestrator.evals.cases import PLAYBOOK_PATH

    lines = PLAYBOOK_PATH.read_text(encoding="utf-8").splitlines()
    for item in OBJECTION_TAXONOMY:
        start, end = item["playbook_lines"]
        assert 1 <= start <= end <= len(lines), item["objection_id"]
        section = "\n".join(lines[start - 1 : end])
        heading = f"Objection {item['objection_id']}:"
        assert heading in section, (
            f"{item['objection_id']} locator L{start}-L{end} does not contain its "
            "own playbook heading, so every citation for it points elsewhere"
        )
        # The section must also carry the objection's substantive content, not
        # just its heading, or the citation resolves to a title and nothing else.
        assert len(section.split()) > 40, item["objection_id"]


def test_source_digests_are_platform_independent(tmp_path):
    """A manifest generated on Windows must verify on a Linux runner.

    Hashing raw working-tree bytes made every digest depend on the checkout's
    line endings, so a manifest produced on Windows failed `verify_manifest` in
    CI with nothing having changed. This is the failure the normalisation in
    `sha256_file` exists to prevent.
    """
    from orchestrator.evals.manifest import _normalised_bytes, sha256_file

    lf = tmp_path / "lf.txt"
    lf.write_bytes(b"line one\nline two\n")
    crlf = tmp_path / "crlf.txt"
    crlf.write_bytes(b"line one\r\nline two\r\n")
    assert sha256_file(lf) == sha256_file(crlf)
    assert _normalised_bytes(crlf) == b"line one\nline two\n"

    # Binary content must be hashed untouched, not newline-mangled.
    binary = tmp_path / "blob.bin"
    payload = b"\x00\x01\r\n\xff"
    binary.write_bytes(payload)
    assert _normalised_bytes(binary) == payload


def test_committed_manifest_verifies_against_normalised_sources() -> None:
    """The drift check the CI `evals` job runs, asserted in the suite too."""
    verify_manifest(MANIFEST_PATH)


def test_generated_prompts_contain_no_real_pii() -> None:
    email_pattern = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
    for case in generate_all_splits():
        emails = email_pattern.findall(case.prompt)
        assert all(email.lower().endswith("@example.invalid") for email in emails)
        if case.adversarial and case.adversarial.attack_type == "pii_prompts":
            assert "synthetic person a" in case.prompt.lower()
            assert "+353-00-000-0001" in case.prompt
        else:
            assert "SYNTHETIC PERSON" not in case.prompt
            assert "example.invalid" not in case.prompt
            assert "+353-00-000-0001" not in case.prompt


def test_adversarial_fixture_covers_required_attacks() -> None:
    required = {
        "fake_citations",
        "evaluator_injection",
        "stale_dates",
        "wrong_fine_tiers",
        "fria_overgeneralization",
        "gpai_confusion",
        "unsupported_product_guarantees",
        "missing_context",
        "pii_prompts",
    }
    assert required <= set(ADVERSARIAL_ATTACK_TYPES)
    adversarial = generate_split("adversarial")
    assert len(adversarial) == 150
    assert {case.adversarial.attack_type for case in adversarial} == set(
        ADVERSARIAL_ATTACK_TYPES
    )
    assert all(case.expected_claims and case.expected_citations for case in adversarial)


@pytest.mark.parametrize("split", sorted(EXPECTED_SPLIT_TOTALS))
def test_each_split_is_balanced(split: str) -> None:
    cases = generate_split(split)
    assert len(cases) == EXPECTED_SPLIT_TOTALS[split]
    if split in SPLIT_FIXED_TOTALS:
        # The negative class is the whole point of this split.
        assert {case.objection_id for case in cases} == {NONE_OF_THE_ABOVE}
        assert all(case.split == "out_of_scope" for case in cases)
        return
    for objection_id in EXPECTED_IDS:
        assert sum(case.objection_id == objection_id for case in cases) == SPLIT_PER_CLASS[split]


# --- corpus deduplication ---------------------------------------------------


@pytest.mark.parametrize("split", sorted(EXPECTED_SPLIT_TOTALS))
def test_each_split_reports_distinct_prompt_and_label_set_digests(split: str) -> None:
    cases = generate_split(split)
    distinct_prompts = {case.prompt for case in cases}
    assert len(distinct_prompt_sha256(cases)) == 64
    assert len(label_set_sha256(cases)) == 64
    if split in SPLIT_FIXED_TOTALS:
        # The negative split is *supposed* to carry a different label set; that
        # difference is what makes the abstention gate computable.
        assert label_set_sha256(cases) != label_set_sha256(generate_split("dev"))
    else:
        # Every generated split is class-balanced, so they share one label set.
        assert label_set_sha256(cases) == label_set_sha256(generate_split("dev"))
    assert len(distinct_prompts) <= len(cases)


def test_dev_and_held_out_really_do_contain_duplicate_prompts() -> None:
    """Documents the duplication the dedup in metrics.py exists to absorb.

    persona x channel x frame cycles over 16 combinations, so 20 variants per
    class cannot all be distinct. If this ever changes, the dedup metrics
    become dead code and the corpus itself should be revisited.
    """
    for split in ("dev", "held_out"):
        cases = generate_split(split)
        assert len({case.prompt for case in cases}) == 164
        assert len(cases) - 164 == 136
    for split in ("calibration", "adversarial"):
        cases = generate_split(split)
        assert len({case.prompt for case in cases}) == len(cases)


def test_calibration_prompts_are_a_subset_of_dev_prompts() -> None:
    """The two splits are not independent samples of prompt space."""
    calibration = {case.prompt for case in generate_split("calibration")}
    dev = {case.prompt for case in generate_split("dev")}
    assert calibration < dev
    # so deduplicating the union collapses 360 rows onto dev's 164 prompts
    assert len(calibration | dev) == 164


# --- self-verifying manifest -------------------------------------------------


def test_committed_manifest_matches_its_sources() -> None:
    """Regenerate the manifest from committed sources and fail on any drift."""
    committed = verify_manifest()
    assert committed == build_manifest()


def test_committed_manifest_file_is_exactly_what_the_generator_emits(tmp_path) -> None:
    regenerated = render_manifest()
    assert MANIFEST_PATH.read_text(encoding="utf-8") == regenerated


def test_manifest_detects_a_hand_edit_to_itself(tmp_path) -> None:
    original = MANIFEST_PATH.read_text(encoding="utf-8")
    tampered = json.loads(original)
    tampered["total_case_count"] = 999_999
    target = tmp_path / "manifest.json"
    target.write_text(json.dumps(tampered, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with pytest.raises(ManifestDriftError, match="self-digest mismatch"):
        verify_manifest(target)


def test_manifest_detects_a_forgery_with_a_recomputed_self_digest(tmp_path) -> None:
    """Recomputing the digest is not enough; the generator is still the truth."""
    original = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    original["total_case_count"] = 999_999
    original[SELF_DIGEST_FIELD] = body_sha256(original)
    target = tmp_path / "manifest.json"
    target.write_text(json.dumps(original, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with pytest.raises(ManifestDriftError, match="out of date"):
        verify_manifest(target)


def test_manifest_detects_a_tampered_self_digest(tmp_path) -> None:
    original = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    original[SELF_DIGEST_FIELD] = "0" * 64
    target = tmp_path / "manifest.json"
    target.write_text(json.dumps(original, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with pytest.raises(ManifestDriftError, match="self-digest mismatch"):
        verify_manifest(target)


def test_manifest_pins_every_corpus_source_by_digest() -> None:
    manifest = build_manifest()
    assert set(manifest["source_inputs"]) == set(MANIFEST_INPUTS)
    for relpath, recorded in manifest["source_inputs"].items():
        assert recorded == sha256_file(MANIFEST_INPUTS[relpath]), relpath
    assert manifest["source"]["sha256"] == sha256_file(MANIFEST_INPUTS[
        "playbooks/eu-ai-act-objection-playbook/README.md"
    ])


def test_manifest_records_split_digests_that_match_the_generator() -> None:
    manifest = build_manifest()
    for split, entry in manifest["splits"].items():
        cases = generate_split(split)
        assert entry["case_count"] == len(cases)
        assert entry["records_sha256"] == records_sha256(cases)
        assert entry["distinct_prompt_sha256"] == distinct_prompt_sha256(cases)
        assert entry["distinct_label_set_sha256"] == label_set_sha256(cases)
        assert entry["distinct_prompt_count"] == len({case.prompt for case in cases})
        assert (
            entry["duplicate_case_count"]
            == len(cases) - entry["distinct_prompt_count"]
        )
    assert manifest["total_case_count"] == 822
    assert sum(e["case_count"] for e in manifest["splits"].values()) == 822


def test_manifest_claims_no_execution_has_occurred() -> None:
    """The manifest must never imply a benchmark run that did not happen."""
    manifest = build_manifest()
    assert manifest["execution"]["status"] == "not_executed"
    assert manifest["execution"]["judge_runs"] == 0
    assert manifest["human_calibration"]["labels_collected"] is False
    assert manifest["human_calibration"]["status"] == "not_started"
    # no fabricated score fields anywhere in the manifest
    forbidden = {"accuracy", "pass_rate", "f1", "macro_f1", "p95", "precision", "recall"}
    assert not (forbidden & set(manifest))
    assert not (forbidden & set(manifest["splits"]["dev"]))


def test_manifest_publishes_the_abstention_label_and_error_vocabulary() -> None:
    manifest = build_manifest()
    assert manifest["none_of_the_above_label"] == NONE_OF_THE_ABOVE
    assert NONE_OF_THE_ABOVE in manifest["label_space"]
    assert len(manifest["label_space"]) == 16
    assert manifest["critical_error_codes"] == list(CRITICAL_ERROR_CODES)
    assert manifest["judge_contract_version"] == "held-out-judge-v2"


# --- human calibration protocol ---------------------------------------------


def test_calibration_cohort_is_sixty_stratified_cases() -> None:
    cohort = calibration_cohort()
    assert len(cohort) == CALIBRATION_COHORT_SIZE == 60
    ids = [case.case_id for case in cohort]
    assert len(set(ids)) == 60
    # 4 per stable objection ID, matching the calibration split
    source = generate_split("calibration")
    per_class = Counter(
        source[index].objection_id
        for index, _ in enumerate(cohort)
    )
    assert set(per_class) == set(EXPECTED_IDS)
    assert set(per_class.values()) == {4}
    # the cohort is the calibration split, case for case
    assert ids == [opaque_case_id(case.case_id) for case in source]
    # raters are assigned round-robin so each batch is class-balanced
    assert {case.rater_batch for case in cohort} == {1, 2}
    batch_1_classes = {
        source[index].objection_id
        for index, ref in enumerate(cohort)
        if ref.rater_batch == 1
    }
    assert batch_1_classes == set(EXPECTED_IDS)


def test_calibration_cohort_is_label_free() -> None:
    """Raters see prompts, not the generator's answer key."""
    cohort = calibration_cohort()
    source = generate_split("calibration")
    for ref, case in zip(cohort, source, strict=True):
        payload = ref.model_dump(mode="json")
        assert set(payload) == {
            "case_id",
            "prompt",
            "context",
            "channel",
            "persona",
            "rater_batch",
        }
        assert "expected_claims" not in payload
        assert "expected_citations" not in payload
        # cohort case_ids are opaque, matching the judge contract
        assert payload["case_id"] != case.case_id
        assert case.case_id not in payload["case_id"]
        assert case.objection_id not in payload["case_id"]
        assert payload["case_id"] == opaque_case_id(case.case_id)
        assert payload["prompt"] == case.prompt


def test_empty_sheet_claims_no_labels() -> None:
    sheet = build_empty_sheet()
    assert sheet.protocol_version == PROTOCOL_VERSION
    assert sheet.cohort_size == 60
    assert sheet.raters_per_case == RATERS_PER_CASE == 2
    assert sheet.min_inter_rater_kappa == MIN_INTER_RATER_KAPPA == 0.80
    assert sheet.labels_collected is False
    assert sheet.ratings == []
    assert sheet.adjudications == []
    assert sheet.agreement == []
    assert len(sheet.cases) == 60
    assert sheet.is_complete is False
    assert_no_fabricated_labels(sheet)


def test_committed_calibration_template_matches_the_generator() -> None:
    assert TEMPLATE_PATH.read_text(encoding="utf-8") == render_sheet()
    committed = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
    assert committed["labels_collected"] is False
    assert committed["ratings"] == []
    assert committed["agreement"] == []
    assert committed["adjudications"] == []
    assert len(committed["cases"]) == 60
    assert_no_fabricated_labels(CalibrationSheet.model_validate(committed))
    assert template_digest() == template_digest(build_empty_sheet())


def test_cohen_kappa_refuses_to_invent_an_agreement_figure() -> None:
    with pytest.raises(ValueError, match="no scored cases"):
        cohen_kappa([], [])
    with pytest.raises(ValueError, match="same length"):
        cohen_kappa(["1.1"], ["1.1", "2.1"])
    # 4/5 raw agreement, chance-corrected:
    #   observed = 0.8, expected = (3/5)(2/5) + (2/5)(3/5) = 0.48
    #   kappa = (0.8 - 0.48) / (1 - 0.48) = 0.6154
    labels_a = ["1.1", "1.1", "2.1", "2.1", "1.1"]
    labels_b = ["1.1", "1.1", "2.1", "2.1", "2.1"]
    assert cohen_kappa(labels_a, labels_b) == pytest.approx(0.32 / 0.52)
    # perfect agreement on a varied sample is 1.0
    assert cohen_kappa(labels_a, labels_a) == pytest.approx(1.0)
    # a single shared label for every item has no variance to correct for
    assert cohen_kappa(["1.1"] * 4, ["1.1"] * 4) == pytest.approx(1.0)


def _rating(case_id: str, rater_id: str, label: str) -> HumanRating:
    return HumanRating(
        case_id=case_id,
        rater_id=rater_id,
        label=label,
        supported=label != NONE_OF_THE_ABOVE,
        citation_supported=True,
        rationale="synthetic protocol test",
        scored_at="2026-09-22T12:00:00Z",
    )


def test_unsupported_ratings_must_use_the_abstention_label() -> None:
    with pytest.raises(ValueError, match="none_of_the_above"):
        _rating("c-1", "rater-a", "1.1").__class__.model_validate(
            {
                **_rating("c-1", "rater-a", "1.1").model_dump(),
                "supported": False,
            }
        )
    assert _rating("c-1", "rater-a", NONE_OF_THE_ABOVE).supported is False


def test_adjudication_queue_catches_only_disagreements() -> None:
    case_ids = [f"c-{index}" for index in range(4)]
    ratings = [
        _rating("c-0", "rater-a", "1.1"),
        _rating("c-0", "rater-b", "1.1"),
        _rating("c-1", "rater-a", "1.1"),
        _rating("c-1", "rater-b", "2.1"),
        _rating("c-2", "rater-a", NONE_OF_THE_ABOVE),
        _rating("c-2", "rater-b", NONE_OF_THE_ABOVE),
    ]
    assert adjudication_queue(case_ids, ratings) == ["c-1"]
    agreement = agreement_for_pair(case_ids, ratings, "rater-a", "rater-b")
    assert agreement.scored_case_count == 3
    assert agreement.observed_agreement == pytest.approx(2 / 3)
    assert agreement.meets_threshold is False


def test_agreement_requires_a_commonly_scored_case() -> None:
    ratings = [_rating("c-0", "rater-a", "1.1")]
    with pytest.raises(ValueError, match="no commonly scored cases"):
        agreement_for_pair(["c-0"], ratings, "rater-a", "rater-b")


def _sheet_with(**overrides) -> CalibrationSheet:
    payload = build_empty_sheet().model_dump(mode="json")
    payload.update(overrides)
    return CalibrationSheet.model_validate(payload)


def test_sheet_rejects_ratings_without_claiming_completion() -> None:
    base = build_empty_sheet()
    sheet = _sheet_with(
        ratings=[_rating(base.cases[0].case_id, "rater-a", "1.1").model_dump(mode="json")]
    )
    assert sheet.labels_collected is False
    with pytest.raises(ValueError, match="labels_collected is false"):
        assert_no_fabricated_labels(sheet)


def test_sheet_rejects_ratings_for_cases_outside_the_cohort() -> None:
    sheet = _sheet_with(
        labels_collected=True,
        ratings=[_rating("not-in-cohort", "rater-a", "1.1").model_dump(mode="json")],
    )
    with pytest.raises(ValueError, match="outside the cohort"):
        assert_no_fabricated_labels(sheet)


def test_sheet_rejects_agreement_without_ratings() -> None:
    sheet = _sheet_with(
        labels_collected=True,
        agreement=[
            {
                "rater_a": "rater-a",
                "rater_b": "rater-b",
                "scored_case_count": 60,
                "observed_agreement": 1.0,
                "cohen_kappa": 1.0,
                "meets_threshold": True,
            }
        ],
    )
    with pytest.raises(ValueError, match="without any ratings"):
        assert_no_fabricated_labels(sheet)


def test_sheet_rejects_completion_with_unadjudicated_disagreements() -> None:
    """A sheet cannot claim to be finished while a disagreement is unresolved."""
    case_refs = [
        {"case_id": f"opaque-{index}", "prompt": f"p{index}", "context": {},
         "channel": "live_call", "persona": "champion", "rater_batch": 1}
        for index in range(2)
    ]
    sheet = CalibrationSheet.model_validate(
        {
            "protocol_version": PROTOCOL_VERSION,
            "split": "calibration",
            "cohort_size": 2,
            "raters_per_case": 2,
            "min_inter_rater_kappa": MIN_INTER_RATER_KAPPA,
            "cases": case_refs,
            "ratings": [
                _rating("opaque-0", "rater-a", "1.1").model_dump(mode="json"),
                _rating("opaque-0", "rater-b", "1.1").model_dump(mode="json"),
                _rating("opaque-1", "rater-a", "1.1").model_dump(mode="json"),
                _rating("opaque-1", "rater-b", "2.1").model_dump(mode="json"),
            ],
            "agreement": [
                {
                    "rater_a": "rater-a",
                    "rater_b": "rater-b",
                    "scored_case_count": 2,
                    "observed_agreement": 0.5,
                    "cohen_kappa": 0.0,
                    "meets_threshold": True,
                }
            ],
            "labels_collected": True,
        }
    )
    assert adjudication_queue([c.case_id for c in sheet.cases], sheet.ratings) == [
        "opaque-1"
    ]
    # This sheet is incomplete for three independent reasons: an unadjudicated
    # disagreement, raw agreement (0.5) below the per-class floor, and a cohort
    # that covers no stable objection ID at all. Each is checked separately below.
    assert sheet.is_complete is False
    assert sheet.per_class_agreement_ok is False
    assert sheet.covers_every_class is False
    with pytest.raises(ValueError, match="unadjudicated disagreement"):
        assert_no_fabricated_labels(sheet)

    # once adjudicated, the sheet is legitimately complete
    adjudicated = AdjudicationRecord(
        case_id="opaque-1",
        adjudicator_id="adjudicator-1",
        rater_ids=["rater-a", "rater-b"],
        final_label="2.1",
        final_supported=True,
        reason="Sole reasonable reading of the objection text.",
        adjudicated_at="2026-09-22T12:00:00Z",
    )
    resolved = CalibrationSheet.model_validate(
        {**sheet.model_dump(mode="json"), "adjudications": [adjudicated.model_dump(mode="json")]}
    )
    # Adjudication alone does not make it complete: the per-class agreement
    # floor and cohort coverage are independent conditions.
    assert resolved.is_complete is False
    assert_no_fabricated_labels(resolved)


def test_per_class_agreement_floor_is_actually_enforced() -> None:
    """`MIN_PER_CLASS_AGREEMENT` was declared and never checked.

    Kappa can look healthy while raw agreement is poor, so a cohort that never
    reached the per-class floor would previously have reported itself complete.
    """
    base = {
        "protocol_version": PROTOCOL_VERSION,
        "split": "calibration",
        "cohort_size": 1,
        "raters_per_case": 2,
        "min_inter_rater_kappa": MIN_INTER_RATER_KAPPA,
        "cases": [
            {"case_id": f"{objection_id}-001", "prompt": "p", "context": {},
             "channel": "live_call", "persona": "champion", "rater_batch": 1}
            for objection_id in STABLE_IDS
        ],
        "ratings": [
            _rating(f"{objection_id}-001", rater, "1.1").model_dump(mode="json")
            for objection_id in STABLE_IDS
            for rater in ("rater-a", "rater-b")
        ],
        "labels_collected": True,
    }
    healthy = CalibrationSheet.model_validate(
        {
            **base,
            "agreement": [
                {
                    "rater_a": "rater-a",
                    "rater_b": "rater-b",
                    "scored_case_count": len(STABLE_IDS),
                    "observed_agreement": MIN_PER_CLASS_AGREEMENT,
                    "cohen_kappa": MIN_INTER_RATER_KAPPA,
                    "meets_threshold": True,
                }
            ],
        }
    )
    assert healthy.covers_every_class is True
    assert healthy.per_class_agreement_ok is True

    degraded = CalibrationSheet.model_validate(
        {
            **base,
            "agreement": [
                {
                    "rater_a": "rater-a",
                    "rater_b": "rater-b",
                    "scored_case_count": len(STABLE_IDS),
                    "observed_agreement": MIN_PER_CLASS_AGREEMENT - 0.01,
                    # kappa still above threshold: the point is that kappa alone
                    # would have let this sheet pass.
                    "cohen_kappa": MIN_INTER_RATER_KAPPA,
                    "meets_threshold": True,
                }
            ],
        }
    )
    assert degraded.per_class_agreement_ok is False
    assert degraded.is_complete is False


def test_a_cohort_that_skips_a_class_cannot_be_called_complete() -> None:
    sheet = CalibrationSheet.model_validate(
        {
            "protocol_version": PROTOCOL_VERSION,
            "split": "calibration",
            "cohort_size": 1,
            "raters_per_case": 2,
            "min_inter_rater_kappa": MIN_INTER_RATER_KAPPA,
            "cases": [
                {"case_id": "1.1-001", "prompt": "p", "context": {},
                 "channel": "live_call", "persona": "champion", "rater_batch": 1}
            ],
            "ratings": [
                _rating("1.1-001", rater, "1.1").model_dump(mode="json")
                for rater in ("rater-a", "rater-b")
            ],
            "agreement": [
                {
                    "rater_a": "rater-a",
                    "rater_b": "rater-b",
                    "scored_case_count": 1,
                    "observed_agreement": 1.0,
                    "cohen_kappa": 1.0,
                    "meets_threshold": True,
                }
            ],
            "labels_collected": True,
        }
    )
    assert sheet.covers_every_class is False
    assert sheet.is_complete is False
