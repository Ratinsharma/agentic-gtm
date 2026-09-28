"""Regenerate the objection-copilot benchmark corpus and its manifest.

The manifest is self-verifying: ``benchmarks/objection-copilot/manifest.json``
records a digest of every committed source it derives from plus a digest of
its own body, and ``verify_manifest()`` recomputes both.

    python benchmarks/objection-copilot/generate.py --manifest
    python benchmarks/objection-copilot/generate.py --manifest --write
    python benchmarks/objection-copilot/generate.py --verify-manifest
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from orchestrator.evals.calibration import (
    TEMPLATE_PATH,
    template_digest,
)
from orchestrator.evals.calibration import (
    write_template as write_calibration_template,
)
from orchestrator.evals.cases import (
    SPLIT_PER_CLASS,
    canonical_json,
    generate_all_splits,
    generate_split,
    records_sha256,
    validate_suite,
)
from orchestrator.evals.manifest import (
    MANIFEST_PATH,
    ManifestDriftError,
    render_manifest,
    verify_manifest,
    write_manifest,
)

_PUBLIC_ROOT = Path(__file__).resolve().parents[1]


def write_jsonl(path: Path, cases, *, split: str) -> None:
    resolved = path.resolve()
    if split == "held_out" and _PUBLIC_ROOT in resolved.parents:
        raise PermissionError("held-out labels cannot be written inside the public benchmarks tree")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for case in cases:
            handle.write(canonical_json(case.model_dump(mode="json")))
            handle.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=[*SPLIT_PER_CLASS, "all"], default="all")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--manifest", action="store_true")
    parser.add_argument(
        "--write",
        action="store_true",
        help="write manifest.json and human_calibration_template.json to disk",
    )
    parser.add_argument(
        "--verify-manifest",
        action="store_true",
        help="fail if the committed manifest has drifted from its sources",
    )
    args = parser.parse_args()

    if args.verify_manifest:
        try:
            verify_manifest()
        except ManifestDriftError as error:
            print(f"MANIFEST DRIFT: {error}", file=sys.stderr)
            return 1
        print(f"manifest OK: {MANIFEST_PATH.relative_to(Path.cwd())}")
        return 0

    if args.write:
        manifest = write_manifest()
        sheet = write_calibration_template()
        print(f"wrote {MANIFEST_PATH}")
        print(f"wrote {TEMPLATE_PATH}")
        print(canonical_json({"manifest_content_sha256": manifest["content_sha256"],
                              "calibration_template_sha256": template_digest(sheet)}))
        return 0

    if args.manifest:
        print(render_manifest(), end="")
        return 0

    if args.output is not None and args.split == "all":
        parser.error("--output requires one --split")
    splits = list(SPLIT_PER_CLASS) if args.split == "all" else [args.split]
    selected = [case for split in splits for case in generate_split(split)]
    validate_suite(generate_all_splits())
    if args.output is not None:
        write_jsonl(args.output, selected, split=args.split)
    print(
        canonical_json(
            {
                "counts": {split: len(generate_split(split)) for split in splits},
                "total": len(selected),
                "records_sha256": {
                    split: records_sha256(generate_split(split)) for split in splits
                },
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
