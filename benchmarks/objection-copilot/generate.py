from __future__ import annotations

import argparse
import json
from pathlib import Path

from orchestrator.evals.cases import (
    SPLIT_PER_CLASS,
    build_manifest,
    canonical_json,
    generate_all_splits,
    generate_split,
    records_sha256,
    validate_suite,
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=[*SPLIT_PER_CLASS, "all"], default="all")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--manifest", action="store_true")
    args = parser.parse_args()
    if args.manifest:
        print(json.dumps(build_manifest(), indent=2, sort_keys=True))
        return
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


if __name__ == "__main__":
    main()
