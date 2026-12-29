"""README stays short. The demo stays local and under two minutes."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_readme_is_under_100_lines():
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    assert len(lines) < 100
    assert "docs/LIMITS.md" in "\n".join(lines)


def test_limits_name_the_gaps():
    text = (ROOT / "docs" / "LIMITS.md").read_text(encoding="utf-8")
    assert "not measured" in text
    assert "no send function" in text
    assert "0/178" in text
    assert "100/102" in text


def test_two_minute_demo_sends_nothing():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "demo_two_minutes.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "nothing was sent" in proc.stdout
    assert "elapsed_seconds" in proc.stdout
