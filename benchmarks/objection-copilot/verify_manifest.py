"""Standalone manifest drift checker.

    python benchmarks/objection-copilot/verify_manifest.py

Exits 0 when ``manifest.json`` matches the committed corpus sources, 1 on any
drift. CI and ``tests/test_objection_taxonomy.py`` both call the same
:func:`orchestrator.evals.manifest.verify_manifest` function, so this script is
a convenience wrapper, not a second implementation.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from orchestrator.evals.manifest import (  # noqa: E402
    MANIFEST_PATH,
    ManifestDriftError,
    verify_manifest,
)


def main() -> int:
    try:
        verify_manifest()
    except ManifestDriftError as error:
        print(f"MANIFEST DRIFT: {error}", file=sys.stderr)
        return 1
    print(f"manifest OK: {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
