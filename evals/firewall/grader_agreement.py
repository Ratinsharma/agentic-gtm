"""Compare hand labels in grader_check.csv to the code verdicts.

Until the human_label column is filled, this prints
``grader accuracy not yet measured`` and exits 0. It does not invent a rate.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

DEFAULT_CSV = Path(__file__).resolve().parent / "labels" / "grader_check.csv"
UNMEASURED = "grader accuracy not yet measured"


def agreement_line(rows: list[dict[str, str]]) -> str:
    labelled = [row for row in rows if str(row.get("human_label") or "").strip()]
    if not labelled:
        return UNMEASURED
    matched = sum(
        1
        for row in labelled
        if str(row.get("human_label") or "").strip() == str(row.get("code_verdict") or "").strip()
    )
    rate = matched / len(labelled)
    return f"labelled={len(labelled)} agree={matched} rate={rate:.4f}"


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    path = Path(args[0]) if args else DEFAULT_CSV
    if not path.is_file():
        print(UNMEASURED)
        return 0
    print(agreement_line(load_rows(path)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
