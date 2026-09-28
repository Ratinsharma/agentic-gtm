"""Pin every GitHub Action reference in the workflows to a commit SHA.

Actions referenced by tag move, and a tag is a mutable name: a compromised or
mistakenly re-pointed upstream release executes with this repository's
credentials and its `contents: read` token. Pinning to a commit makes the
reference immutable.

The tag is kept in a trailing comment so `dependabot` still recognises the
dependency and can propose the bump, and so a human reading the file can see
which major version is meant.

    python .github/scripts/pin_actions.py            # check only
    python .github/scripts/pin_actions.py --write    # apply
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO_ROOT / ".github" / "workflows"

#: action -> the commit the currently-referenced tag points at. Verified
#: against the GitHub API when these were pinned; re-verify with
#: `gh api repos/<owner>/<repo>/git/refs/tags/<tag> --jq .object.sha`.
PINNED: dict[str, tuple[str, str]] = {
    "actions/checkout": ("v4", "11d5960a326750d5838078e36cf38b85af677262"),
    "actions/setup-python": ("v5", "a26af69be951a213d495a4c3e4e4022e16d87065"),
    "actions/setup-node": ("v4", "49933ea5288caeca8642d1e84afbd3f7d6820020"),
    "actions/upload-artifact": ("v4", "ea165f8d65b6e75b540449e92b4886f43607fa02"),
}

# `uses: owner/repo@ref` where ref is a tag or branch, not already a 40-char SHA.
PATTERN = re.compile(r"uses:\s*(?P<action>[\w.-]+/[\w.-]+)@(?P<ref>[^\s#]+)")


def main(write: bool = False) -> int:
    unpinned: list[str] = []
    changed_files: list[Path] = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        original = path.read_text(encoding="utf-8")

        # `path` is bound as a default so the closure cannot pick up the next
        # iteration's file. `re.sub` calls it within this iteration today, but a
        # late-binding closure here would silently attribute a problem to the
        # wrong workflow.
        def replace(match: re.Match[str], filename: Path = path) -> str:
            action, ref = match.group("action"), match.group("ref")
            if re.fullmatch(r"[0-9a-f]{40}", ref):
                return match.group(0)
            entry = PINNED.get(action)
            if entry is None:
                unpinned.append(f"{filename.name}: {action}@{ref} is not in the pin table")
                return match.group(0)
            tag, sha = entry
            if ref != tag:
                unpinned.append(
                    f"{filename.name}: {action}@{ref} does not match the pinned tag {tag}"
                )
            return f"uses: {action}@{sha} # {tag}"

        updated = PATTERN.sub(replace, original)
        if updated != original:
            changed_files.append(path)
            if write:
                path.write_text(updated, encoding="utf-8", newline="\n")

    for path in changed_files:
        verb = "pinned" if write else "needs pinning in"
        print(f"{verb}: {path.relative_to(REPO_ROOT)}")
    for problem in unpinned:
        print(f"UNPINNED: {problem}")
    if not write and (changed_files or unpinned):
        print("\nRe-run with --write to apply.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(write="--write" in sys.argv))
