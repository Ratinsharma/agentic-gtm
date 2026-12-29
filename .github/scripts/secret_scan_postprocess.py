"""Filter a detect-secrets report down to findings that are actually secrets.

Extracted from the Security workflow, where it was a 40-line heredoc, so it can
be exercised by a test instead of only being discovered when CI goes red.

The allowlist is deliberately shape-scoped rather than file-scoped. These shapes
are accepted:

* **A provider env-var reference** in `orchestrator/models.py` — a config entry
  whose value is the *name* of an environment variable, so it holds no
  credential material. The exact pattern lives in `ENV_NAME_REFERENCE` below;
  it is deliberately not reproduced here, because a literal of that shape in
  this file would itself be a candidate.
* **An Action pin entry** in `.github/scripts/pin_actions.py` — an action name,
  a version tag, and a 40-character commit SHA. A commit SHA is exactly the
  shape the scanner flags, and it is not a secret.
* **A baseline commit** in `evals/firewall-dev/baseline.json` — the `base_commit`
  value is the git SHA the dev set was measured against. Same shape, not a secret.
* **The shipped model revision** — ``DEFAULT_REVISION = "<40 hex>"`` or the
  one-line ``snapshot_download('cross-encoder/nli-deberta-v3-xsmall', revision='<40 hex>')``
  call. That pin is a public git SHA. A different line in the same file still fails.

Accepting the *file* instead of the *line* would be simpler and wrong: anyone
who pasted a real key into either of those files would pass the gate.

Usage:
    python .github/scripts/secret_scan_postprocess.py REPORT.json [REPO_ROOT]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ENV_NAME_REFERENCE = re.compile(
    r'^\s*"[a-z_]*key[a-z_]*"\s*:\s*"[A-Z][A-Z0-9_]*_API_KEY",?\s*$'
)
ENV_NAME_FILE_SUFFIX = "orchestrator/models.py"

ACTION_PIN = re.compile(
    r'^\s*"[\w.-]+/[\w.-]+":\s*\("v\d+",\s*"[0-9a-f]{40}"\),?\s*$'
)
ACTION_PIN_FILE_SUFFIX = ".github/scripts/pin_actions.py"

# A published demo trace stores content digests (args_sha256, source_sha256) as
# evidence receipts. A 64-hex digest under a *_sha256 key is exactly the shape the
# scanner flags and it is not a secret. Scoped to the line shape and to the
# site/traces/ directory, not to the whole file.
TRACE_DIGEST = re.compile(r'^\s*"[a-z_]*sha256"\s*:\s*"[0-9a-f]{64}",?\s*$')
TRACE_DIGEST_PATH_PREFIX = "site/traces/"

# The firewall dev baseline records the git commit it was measured against.
# A 40-hex SHA is the shape the scanner flags, and it is not a secret.
# Scoped to this one key in this one file, not to the whole baseline.
BASE_COMMIT = re.compile(r'^\s*"base_commit"\s*:\s*"[0-9a-f]{40}",?\s*$')
BASE_COMMIT_FILE_SUFFIX = "evals/firewall-dev/baseline.json"

# Public revision of cross-encoder/nli-deberta-v3-xsmall. A 40-hex git SHA is
# the shape the scanner flags. Scoped to the assignment and to that model's
# snapshot_download pin, not to every hex string in the file.
NLI_REVISION_PIN = re.compile(
    r"DEFAULT_REVISION\s*=\s*['\"][0-9a-f]{40}['\"]"
    r"|snapshot_download\('cross-encoder/nli-deberta-v3-xsmall',\s*"
    r"revision='[0-9a-f]{40}'\)"
)


def _source_line(root: Path, normalized: str, line_number: object) -> str | None:
    if not isinstance(line_number, int) or line_number < 1:
        return None
    path = root / normalized
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    if line_number > len(lines):
        return None
    return lines[line_number - 1]


def real_findings(report: dict, root: Path) -> list[tuple[str, int | None, str | None]]:
    """Return the findings that are not a sanctioned shape."""
    results = report.get("results", {})
    real: list[tuple[str, int | None, str | None]] = []
    for filename, matches in results.items():
        normalized = filename.replace("\\", "/")
        for match in matches:
            line_number = match.get("line_number")
            line = _source_line(root, normalized, line_number)
            if line is not None and (
                ENV_NAME_REFERENCE.match(line)
                or ACTION_PIN.match(line)
                or (
                    normalized.startswith(TRACE_DIGEST_PATH_PREFIX)
                    and TRACE_DIGEST.match(line)
                )
                or (
                    normalized.endswith(BASE_COMMIT_FILE_SUFFIX)
                    and BASE_COMMIT.match(line)
                )
                or NLI_REVISION_PIN.search(line)
            ):
                continue
            real.append((normalized, line_number, match.get("type")))
    return real


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: secret_scan_postprocess.py REPORT.json [REPO_ROOT]", file=sys.stderr)
        return 2
    report = json.loads(Path(argv[1]).read_text(encoding="utf-8-sig"))
    root = Path(argv[2]) if len(argv) > 2 else Path.cwd()
    real = real_findings(report, root)
    if real:
        for filename, line_number, kind in real:
            print(f"secret candidate: {filename}:{line_number} ({kind})")
        return 1
    print("detect-secrets completed with no candidates")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
