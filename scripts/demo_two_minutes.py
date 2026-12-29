"""Local demo. No API key. No fetch. Nothing is sent."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from orchestrator.cli import main  # noqa: E402


def _run(argv: list[str]) -> None:
    try:
        main(argv)
    except SystemExit as exc:
        if exc.code not in (0, None):
            raise SystemExit(exc.code) from exc


def main_demo() -> int:
    started = time.perf_counter()
    root = Path(tempfile.mkdtemp(prefix="agtm-demo-"))
    try:
        _run(["doctor"])
        store = root / "gtm.db"
        _run(
            [
                "work",
                "--store",
                str(store),
                "--account",
                "harbourline-logistics",
                "--pack",
                "fieldstone-demo",
            ]
        )
        pages = root / "pages.json"
        book = root / "book.json"
        page = [{"url": "https://example.com/harbourline", "text": "Harbourline ships freight.", "account": "harbourline-logistics"}]
        pages.write_text(json.dumps(page), encoding="utf-8")
        _run(["morning", "--book", str(book), "--today", "2026-12-29", "--pages", str(pages), "--product", "Fieldstone"])
        page[0]["text"] = "Harbourline ships freight.\nFieldstone Starter is listed at US$49.\n"
        pages.write_text(json.dumps(page), encoding="utf-8")
        _run(["morning", "--book", str(book), "--today", "2026-12-30", "--pages", str(pages), "--product", "Fieldstone"])
    finally:
        shutil.rmtree(root, ignore_errors=True)
    elapsed = time.perf_counter() - started
    print(f"elapsed_seconds {elapsed:.3f}")
    print("nothing was sent")
    if elapsed >= 120:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main_demo())
