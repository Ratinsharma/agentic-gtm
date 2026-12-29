"""Install dist/*.whl into an empty directory and load the demo pack."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> None:
    wheels = sorted(Path("dist").glob("*.whl"))
    if len(wheels) != 1:
        raise SystemExit(f"expected one wheel, found {len(wheels)}")
    target = Path(tempfile.mkdtemp(prefix="agtm-wheel-"))
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(target), str(wheels[0])],
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(target)
    script = Path(__file__).resolve().parent / "check_installed_pack.py"
    subprocess.check_call([sys.executable, str(script)], env=env)


if __name__ == "__main__":
    main()
