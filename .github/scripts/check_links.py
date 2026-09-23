#!/usr/bin/env python3
"""Fail if any relative Markdown link target is missing on disk.

Only relative links are checked (deterministic, no network). Scheme links
(http/https/mailto/...), pure anchors (#foo), links inside fenced code blocks,
and links inside inline code spans are ignored.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

REPO_ROOT = Path(__file__).resolve().parents[2]

INLINE_LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]+)")
REF_DEF_RE = re.compile(r"^\s*\[[^\]]+\]:\s*(<[^>]*>|\S+)")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")

SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
}


def iter_markdown_files(root: Path) -> list[Path]:
    files = []
    for path in sorted(root.rglob("*.md")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        files.append(path)
    return files


def extract_targets(line: str) -> list[str]:
    line = INLINE_CODE_RE.sub("", line)
    targets = []
    for match in INLINE_LINK_RE.finditer(line):
        targets.append(match.group(1))
    ref_match = REF_DEF_RE.match(line)
    if ref_match:
        targets.append(ref_match.group(1))
    return targets


def normalize(raw: str) -> str:
    target = raw.strip()
    if target.startswith("<") and target.endswith(">"):
        target = target[1:-1].strip()
    return target


def is_skippable(target: str) -> bool:
    if not target or target.startswith("#"):
        return True
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return True
    return False


def resolve_target(md_file: Path, target: str) -> Path | None:
    path_part = unquote(target.split("#", 1)[0].split("?", 1)[0])
    if not path_part:
        return None
    if path_part.startswith("/"):
        return (REPO_ROOT / path_part.lstrip("/")).resolve()
    return (md_file.parent / path_part).resolve()


def main() -> int:
    md_files = iter_markdown_files(REPO_ROOT)
    missing: list[tuple[str, int, str]] = []
    checked = 0

    for md_file in md_files:
        rel_md = md_file.relative_to(REPO_ROOT).as_posix()
        in_fence = False
        fence_marker = ""
        try:
            text = md_file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = md_file.read_text(encoding="utf-8", errors="replace")

        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                marker = stripped[:3]
                if not in_fence:
                    in_fence = True
                    fence_marker = marker
                elif marker == fence_marker:
                    in_fence = False
                    fence_marker = ""
                continue
            if in_fence:
                continue

            for raw in extract_targets(line):
                target = normalize(raw)
                if is_skippable(target):
                    continue
                resolved = resolve_target(md_file, target)
                if resolved is None:
                    continue
                checked += 1
                if not resolved.exists():
                    missing.append((rel_md, lineno, target))

    if missing:
        print("Missing relative markdown link targets:")
        for rel_md, lineno, target in missing:
            print(f"  {rel_md}:{lineno}: {target}")
        print(f"\n{len(missing)} broken relative link(s) found.")
        return 1

    print(
        f"OK: {checked} relative link(s) checked "
        f"across {len(md_files)} markdown file(s)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
