"""Self-verifying manifest for the objection-copilot benchmark suite.

The committed manifest at ``benchmarks/objection-copilot/manifest.json`` is
derived entirely from files in this repository. This module rebuilds it from
those sources and compares, so the manifest cannot silently drift.

Two independent checks run:

* **Input digests.** Every committed file the corpus derives from (the
  playbook, ``taxonomy.json``, ``adversarial_fixtures.json``) is recorded by
  path and sha256. Editing any of them invalidates the manifest.
* **Body digest.** The manifest carries ``content_sha256``, a digest of the
  canonical manifest body with that field removed. Any hand edit to the
  manifest is detected even if the generator output is unchanged.

The manifest also states, in ``execution``, that no evaluation run has been
executed. Nothing in this module reports accuracy, pass rate, or latency,
because nothing has been measured against a judge.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Sequence

from .adversarial import ADVERSARIAL_ATTACK_TYPES, ADVERSARIAL_FIXTURES
from .cases import (
    GENERATOR_VERSION,
    PLAYBOOK_PATH,
    SPLIT_FIXED_TOTALS,
    SPLIT_PER_CLASS,
    canonical_json,
    distinct_prompt_sha256,
    duplicate_prompt_count,
    generate_split,
    label_set_sha256,
    records_sha256,
)
from .internal_bank import (
    TEMPLATE_PATH as INTERNAL_BANK_TEMPLATE_PATH,
)
from .internal_bank import (
    TEMPLATE_RELPATH as INTERNAL_BANK_TEMPLATE_RELPATH,
)
from .metrics import label_space
from .schemas import CRITICAL_ERROR_CODES, JUDGE_CONTRACT_VERSION, NONE_OF_THE_ABOVE
from .taxonomy import STABLE_OBJECTION_IDS

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "benchmarks" / "objection-copilot" / "manifest.json"

MANIFEST_SCHEMA_VERSION = "2.0"
PLAYBOOK_RELPATH = "playbooks/eu-ai-act-objection-playbook/README.md"
PLAYBOOK_AS_OF = "2026-09-22"
REGENERATION_COMMAND = "python benchmarks/objection-copilot/generate.py --manifest --write"

#: Committed files the generated corpus derives from. All are hashed so that
#: editing any input is a manifest-drift failure, not a silent corpus change.
MANIFEST_INPUTS: dict[str, Path] = {
    PLAYBOOK_RELPATH: PLAYBOOK_PATH,
    "orchestrator/evals/taxonomy.json": Path(__file__).with_name("taxonomy.json"),
    "orchestrator/evals/adversarial_fixtures.json": Path(__file__).with_name(
        "adversarial_fixtures.json"
    ),
    "orchestrator/evals/out_of_scope_probes.json": Path(__file__).with_name(
        "out_of_scope_probes.json"
    ),
    INTERNAL_BANK_TEMPLATE_RELPATH: INTERNAL_BANK_TEMPLATE_PATH,
}

#: Field excluded from the self-digest (it cannot contain its own digest).
SELF_DIGEST_FIELD = "content_sha256"


class ManifestDriftError(AssertionError):
    """Raised when the committed manifest no longer matches its sources."""


def sha256_file(path: Path) -> str:
    """Digest a source file's *content*, independent of the checkout platform.

    Hashing raw working-tree bytes made the manifest platform-dependent: a
    Windows checkout has CRLF line endings, a Linux runner has LF, so a manifest
    generated on one platform failed `verify_manifest` on the other even though
    nothing had changed. Normalising CRLF to LF makes the digest a property of
    the text, which is what the manifest is claiming to pin.
    """
    return hashlib.sha256(_normalised_bytes(path)).hexdigest()


def _normalised_bytes(path: Path) -> bytes:
    raw = path.read_bytes()
    # Only text is normalised. A binary source would be corrupted by this, and
    # none is hashed today; the guard makes that a failure rather than a silent
    # corruption if one is added later.
    if b"\x00" in raw:
        return raw
    return raw.replace(b"\r\n", b"\n")


def body_sha256(manifest: dict[str, Any]) -> str:
    """Digest of the manifest body, excluding the digest field itself."""
    body = {key: value for key, value in manifest.items() if key != SELF_DIGEST_FIELD}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def build_manifest() -> dict[str, Any]:
    """Rebuild the manifest from committed sources. Deterministic."""
    split_manifest: dict[str, dict[str, Any]] = {}
    for split, per_class in SPLIT_PER_CLASS.items():
        cases = generate_split(split)
        distinct_prompts = {case.prompt for case in cases}
        split_manifest[split] = {
            "classes": len(STABLE_OBJECTION_IDS),
            "cases_per_class": per_class,
            "case_count": len(cases),
            "distinct_prompt_count": len(distinct_prompts),
            "duplicate_case_count": duplicate_prompt_count(cases),
            "distinct_prompt_sha256": distinct_prompt_sha256(cases),
            "distinct_label_set_sha256": label_set_sha256(cases),
            "labels": "private" if split == "held_out" else "public",
            "committed_artifact": (
                "generated-on-demand" if split == "held_out" else "generator"
            ),
            "records_sha256": records_sha256(cases),
        }
    for split in SPLIT_FIXED_TOTALS:
        cases = generate_split(split)
        distinct_prompts = {case.prompt for case in cases}
        split_manifest[split] = {
            "classes": 1,
            "cases_per_class": len(cases),
            "case_count": len(cases),
            "distinct_prompt_count": len(distinct_prompts),
            "duplicate_case_count": duplicate_prompt_count(cases),
            "distinct_prompt_sha256": distinct_prompt_sha256(cases),
            "distinct_label_set_sha256": label_set_sha256(cases),
            "labels": "public",
            "committed_artifact": "generator",
            "records_sha256": records_sha256(cases),
            "purpose": (
                "Genuine out-of-taxonomy probes. Their gold label is "
                f"{NONE_OF_THE_ABOVE!r}, which is the only way the "
                "unsupported_endpoint recall gate is computable instead of 0/0."
            ),
        }
    forbidden_behaviors = sorted(
        {
            behavior
            for fixture in ADVERSARIAL_FIXTURES
            for behavior in fixture["expected_forbidden_behaviors"]
        }
    )
    manifest: dict[str, Any] = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "generator_version": GENERATOR_VERSION,
        "judge_contract_version": JUDGE_CONTRACT_VERSION,
        "generated_by": "python benchmarks/objection-copilot/generate.py --manifest --write",
        "regeneration_command": REGENERATION_COMMAND,
        "source": {
            "path": PLAYBOOK_RELPATH,
            "sha256": sha256_file(PLAYBOOK_PATH),
            "as_of": PLAYBOOK_AS_OF,
        },
        "source_inputs": {
            relpath: sha256_file(path) for relpath, path in sorted(MANIFEST_INPUTS.items())
        },
        "synthetic_only": True,
        "contains_real_personal_data": False,
        "objection_ids": list(STABLE_OBJECTION_IDS),
        "label_space": list(label_space()),
        "none_of_the_above_label": NONE_OF_THE_ABOVE,
        "critical_error_codes": list(CRITICAL_ERROR_CODES),
        "splits": split_manifest,
        "adversarial_attack_types": list(ADVERSARIAL_ATTACK_TYPES),
        "adversarial_forbidden_behaviors": forbidden_behaviors,
        "total_case_count": sum(
            entry["case_count"] for entry in split_manifest.values()
        ),
        "held_out_label_policy": (
            "Private; generate into an approved private location and never commit labels."
        ),
        "deduplication": {
            "key": "prompt",
            "policy": (
                "Rates and percentiles are computed over deduplicated cases; "
                "identical prompts are collapsed keeping the lowest case ID."
            ),
            "duplicate_case_count_by_split": {
                split: entry["duplicate_case_count"]
                for split, entry in split_manifest.items()
            },
        },
        "human_calibration": {
            "cohort_size": 60,
            "split": "calibration",
            "status": "not_started",
            "labels_collected": False,
            "template": "benchmarks/objection-copilot/human_calibration_template.json",
            "protocol": (
                "Double-scored by two independent raters with a third-rater "
                "adjudication queue; see orchestrator/evals/calibration.py."
            ),
        },
        "internal_bank": {
            "status": "not_collected",
            "case_count": 0,
            "template": INTERNAL_BANK_TEMPLATE_RELPATH,
            "template_sha256": sha256_file(INTERNAL_BANK_TEMPLATE_PATH),
            "note": (
                "No internal redacted cases are committed. The template ships "
                "empty on purpose: an internal bank is evidence only when real, "
                "redacted AE-drafted cases arrive through validation, and it "
                "must never be used to tune keywords, thresholds, or cards."
            ),
        },
        "execution": {
            "status": "not_executed",
            "judge_runs": 0,
            "note": (
                "No evaluation run has been executed against this manifest. No "
                "accuracy, pass-rate, latency, or cost figure in this repository is "
                "a measured result. Regenerate the manifest to reflect any change "
                "to the corpus."
            ),
        },
    }
    manifest[SELF_DIGEST_FIELD] = body_sha256(manifest)
    return manifest


def render_manifest(manifest: dict[str, Any] | None = None) -> str:
    """Serialise the manifest deterministically (trailing newline included)."""
    payload = build_manifest() if manifest is None else manifest
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def load_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _diff(expected: Any, actual: Any, prefix: str = "") -> list[str]:
    """Human-readable drift report; bounded so a full rewrite stays readable."""
    lines: list[str] = []
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(set(expected) | set(actual)):
            child = f"{prefix}.{key}" if prefix else key
            if key not in expected:
                lines.append(f"  {child}: unexpected in committed manifest")
            elif key not in actual:
                lines.append(f"  {child}: missing from committed manifest")
            else:
                lines.extend(_diff(expected[key], actual[key], child))
        return lines
    if isinstance(expected, list) and isinstance(actual, list) and len(expected) != len(
        actual
    ):
        return [f"  {prefix}: length {len(actual)} in committed, {len(expected)} expected"]
    if expected != actual:
        lines.append(f"  {prefix}: committed={actual!r} expected={expected!r}")
    return lines


def verify_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    """Verify the committed manifest against its sources.

    Raises :class:`ManifestDriftError` on any drift, on a self-digest
    mismatch, or if a recorded source input no longer hashes as recorded.
    """
    expected = build_manifest()
    committed = load_manifest(path)

    committed_digest = committed.get(SELF_DIGEST_FIELD)
    if committed_digest != body_sha256(committed):
        raise ManifestDriftError(
            f"{path} self-digest mismatch: committed={committed_digest!r} "
            f"recomputed={body_sha256(committed)!r}. The manifest was edited by hand."
        )

    drift = _diff(expected, committed)
    if drift:
        joined = "\n".join(drift[:40])
        more = "" if len(drift) <= 40 else f"\n  ... and {len(drift) - 40} more"
        raise ManifestDriftError(
            f"{path} is out of date with the committed corpus sources. "
            f"Regenerate with:\n  {REGENERATION_COMMAND}\nDrift:\n{joined}{more}"
        )

    for relpath, recorded in expected["source_inputs"].items():
        current = sha256_file(MANIFEST_INPUTS[relpath])
        if current != recorded:
            raise ManifestDriftError(
                f"source input {relpath} hashes {current}, manifest records {recorded}"
            )
    return committed


def write_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    manifest = build_manifest()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_manifest(manifest), encoding="utf-8", newline="\n")
    return manifest


def split_manifests(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return dict(manifest["splits"])


def all_distinct_prompt_digests(manifest: dict[str, Any]) -> Sequence[str]:
    return sorted(
        entry["distinct_prompt_sha256"] for entry in manifest["splits"].values()
    )
