"""Shared paid-eval entry: estimate, confirm, one cap across both runners."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "run_paid_evals.py"


def _load():
    spec = importlib.util.spec_from_file_location("run_paid_evals_for_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_no_key_prints_not_run_without_numbers(capsys: pytest.CaptureFixture[str]) -> None:
    module = _load()
    code = module.main([], environ={})
    out = capsys.readouterr().out
    assert code == 0
    assert out == "not run\n"
    assert not any(char.isdigit() for char in out)


def test_blank_key_is_not_run(capsys: pytest.CaptureFixture[str]) -> None:
    module = _load()
    code = module.main([], environ={"ANTHROPIC_API_KEY": "   "})
    assert code == 0
    assert capsys.readouterr().out == "not run\n"


def test_over_cap_does_not_call_runners(capsys: pytest.CaptureFixture[str]) -> None:
    module = _load()

    def boom(*_args, **_kwargs):  # type: ignore[no-untyped-def]
        raise AssertionError("runner must not be called")

    code = module.main(
        ["--max-usd", "0.01", "--yes"],
        environ={"ANTHROPIC_API_KEY": "test-key"},
        firewall_runner=boom,
        normalizer_runner=boom,
    )
    out = capsys.readouterr().out
    assert code == 1
    assert "combined estimate exceeds --max-usd" in out
    assert "estimate_usd=" in out


def test_decline_skips_both_runners(capsys: pytest.CaptureFixture[str]) -> None:
    module = _load()
    calls: list[str] = []

    def boom(*_args, **_kwargs):  # type: ignore[no-untyped-def]
        calls.append("called")
        return 0

    code = module.main(
        ["--max-usd", "40"],
        environ={"ANTHROPIC_API_KEY": "test-key"},
        firewall_runner=boom,
        normalizer_runner=boom,
        confirm=lambda _prompt: "n",
    )
    out = capsys.readouterr().out
    assert code == 2
    assert calls == []
    assert "Proceed with both paid evals" in out
    assert "not confirmed" in out
    assert "combined_usd=" in out


def test_yes_runs_firewall_then_normalizer_under_one_cap(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    module = _load()
    seen: dict[str, object] = {}

    def firewall(argv, environ=None, results_dir=None):  # type: ignore[no-untyped-def]
        seen["fw"] = list(argv)
        seen["fw_env"] = environ["ANTHROPIC_API_KEY"]
        dest = Path(results_dir)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "2026-12-20-abc.json").write_text(json.dumps({"spend_usd": 1.5}), encoding="utf-8")
        return 0

    def normalizer(argv, environ=None, results_dir=None):  # type: ignore[no-untyped-def]
        seen["nz"] = list(argv)
        seen["nz_dir"] = Path(results_dir)
        return 0

    fw_dir = tmp_path / "fw"
    nz_dir = tmp_path / "nz"
    code = module.main(
        ["--yes"],
        environ={"ANTHROPIC_API_KEY": "test-key"},
        firewall_runner=firewall,
        normalizer_runner=normalizer,
        firewall_results=fw_dir,
        normalizer_results=nz_dir,
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "Proceed" not in out
    fw = seen["fw"]
    assert isinstance(fw, list)
    assert fw[fw.index("--arms") + 1] == "A,B,C"
    assert fw[fw.index("--k") + 1] == "3"
    assert "--yes" in fw
    firewall_cap = float(fw[fw.index("--max-usd") + 1])
    assert firewall_cap < 40
    nz = seen["nz"]
    assert isinstance(nz, list)
    assert nz[nz.index("--k") + 1] == "5"
    remaining = float(nz[nz.index("--max-usd") + 1])
    assert remaining == pytest.approx(38.5)
    assert seen["nz_dir"] == nz_dir
    assert seen["fw_env"] == "test-key"


def test_firewall_failure_skips_normalizer(tmp_path: Path) -> None:
    module = _load()
    calls: list[str] = []

    def firewall(_argv, environ=None, results_dir=None):  # type: ignore[no-untyped-def]
        calls.append("fw")
        return 1

    def normalizer(_argv, environ=None, results_dir=None):  # type: ignore[no-untyped-def]
        calls.append("nz")
        return 0

    code = module.main(
        ["--yes", "--max-usd", "40"],
        environ={"ANTHROPIC_API_KEY": "test-key"},
        firewall_runner=firewall,
        normalizer_runner=normalizer,
        firewall_results=tmp_path / "fw",
        normalizer_results=tmp_path / "nz",
    )
    assert code == 1
    assert calls == ["fw"]


def test_shell_entry_points_delegate() -> None:
    shell = (REPO / "scripts" / "run_paid_evals.sh").read_text(encoding="utf-8")
    powershell = (REPO / "scripts" / "run_paid_evals.ps1").read_text(encoding="utf-8")
    assert "run_paid_evals.py" in shell
    assert "run_paid_evals.py" in powershell
    assert "ANTHROPIC" not in shell
    assert "ANTHROPIC" not in powershell
