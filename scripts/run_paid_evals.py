"""One entry point for the two paid evals under a shared ``--max-usd`` cap.

Runs the firewall eval (arms A, B, C, k=3) and then the held-out LLM normalizer
(k=5). Prints both estimates before any call. Asks for confirmation unless
``--yes``. No ``ANTHROPIC_API_KEY``: print ``not run``, exit 0, write nothing.

    python scripts/run_paid_evals.py --max-usd 40 --yes
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evals.firewall.cost import estimate_cost  # noqa: E402
from evals.firewall.frozen import SET_ROOT, load_companies, load_tasks  # noqa: E402
from evals.firewall.run_eval import (  # noqa: E402
    format_estimate,
    measured_chars,
)
from evals.firewall.run_eval import main as firewall_main  # noqa: E402
from orchestrator.firewall.pack import load_pack  # noqa: E402
from orchestrator.models import load_pricing  # noqa: E402

DEFAULT_CAP = 40.0
FIREWALL_RESULTS = SET_ROOT / "results"
Confirm = Callable[[str], str]
Runner = Callable[..., int]


def load_normalizer() -> object:
    path = REPO_ROOT / "benchmarks" / "objection-copilot" / "llm_normalizer_eval.py"
    spec = importlib.util.spec_from_file_location("llm_normalizer_eval", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load llm_normalizer_eval")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def firewall_estimate(pricing: Mapping[str, object] | None = None) -> object:
    price_table = dict(load_pricing() if pricing is None else pricing)
    companies = load_companies()
    pack = load_pack("fieldstone-demo")
    page_chars, pack_chars = measured_chars(companies, pack)
    return estimate_cost(
        price_table,
        page_chars=page_chars,
        pack_chars=pack_chars,
        task_count=len(load_tasks()),
        k=3,
        arms=("A", "B", "C"),
        writer_model="claude-sonnet-5-5",
        grader_model="claude-haiku-5-5",
        batch=False,
    )


def _money(value: float) -> str:
    return f"{value:.6f}"


def _combined(firewall_usd: object, normalizer_usd: object) -> float | str:
    if isinstance(firewall_usd, str) or isinstance(normalizer_usd, str):
        return "unknown"
    if isinstance(firewall_usd, bool) or isinstance(normalizer_usd, bool):
        return "unknown"
    if not isinstance(firewall_usd, (int, float)) or not isinstance(normalizer_usd, (int, float)):
        return "unknown"
    return float(firewall_usd) + float(normalizer_usd)


def _json_files(directory: Path) -> set[Path]:
    if not directory.exists():
        return set()
    return {path.resolve() for path in directory.glob("*.json") if path.is_file()}


def _read_spend(path: Path) -> float | str | None:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or "spend_usd" not in payload:
        return None
    value = payload["spend_usd"]
    if value == "unknown":
        return "unknown"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _confirm(prompt: str, confirm: Confirm | None) -> bool:
    print(prompt, end="", flush=True)
    try:
        answer = confirm(prompt) if confirm is not None else input()
    except EOFError:
        answer = ""
    return answer.strip().casefold() in {"y", "yes"}


def main(
    argv: Sequence[str] | None = None,
    environ: Mapping[str, str] | None = None,
    firewall_runner: Runner | None = None,
    normalizer_runner: Runner | None = None,
    confirm: Confirm | None = None,
    firewall_results: Path | None = None,
    normalizer_results: Path | None = None,
    pricing: Mapping[str, object] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-usd", type=float, default=DEFAULT_CAP)
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)
    env = environ if environ is not None else __import__("os").environ
    key = str(env.get("ANTHROPIC_API_KEY") or "").strip()
    if not key:
        print("not run")
        return 0
    if float(args.max_usd) < 0:
        print("max-usd must be >= 0")
        return 2

    normalizer = load_normalizer()
    price_table = dict(load_pricing() if pricing is None else pricing)
    corpus = json.loads(normalizer.CORPUS_PATH.read_text(encoding="utf-8"))  # type: ignore[attr-defined]
    fw = firewall_estimate(price_table)
    nz = normalizer.estimate_cost(price_table, corpus["items"], k=5)  # type: ignore[attr-defined]
    print(format_estimate(fw))
    print(normalizer.format_estimate(nz))  # type: ignore[attr-defined]
    combined = _combined(fw.usd, nz["usd"])
    print(f"combined_usd={combined} cap_usd={_money(float(args.max_usd))}")
    if isinstance(combined, float) and combined > float(args.max_usd):
        print("combined estimate exceeds --max-usd")
        return 1

    if not args.yes:
        accepted = _confirm("Proceed with both paid evals under the shared cap? [y/N] ", confirm)
        if not accepted:
            print("not confirmed")
            return 2

    if isinstance(nz["usd"], str) or isinstance(fw.usd, str):
        firewall_cap = float(args.max_usd)
    else:
        firewall_cap = max(0.0, float(args.max_usd) - float(nz["usd"]))

    fw_dir = firewall_results if firewall_results is not None else FIREWALL_RESULTS
    nz_dir = normalizer_results if normalizer_results is not None else normalizer.RESULTS_DIR  # type: ignore[attr-defined]
    before = _json_files(fw_dir)
    run_firewall = firewall_runner or firewall_main
    code = run_firewall(
        [
            "--arms",
            "A,B,C",
            "--k",
            "3",
            "--model",
            "claude-sonnet-5-5",
            "--grader-model",
            "claude-haiku-5-5",
            "--max-usd",
            _money(firewall_cap),
            "--yes",
        ],
        environ=env,
        results_dir=fw_dir,
    )
    if code != 0:
        return code
    created = sorted(_json_files(fw_dir) - before)
    if len(created) != 1:
        print("firewall result missing; normalizer not run")
        return 1
    spend = _read_spend(created[0])
    if not isinstance(spend, float):
        print("firewall spend unknown; normalizer not run")
        return 1
    remaining = float(args.max_usd) - spend
    if remaining < 0:
        print("firewall spend exceeded --max-usd; normalizer not run")
        return 1
    if isinstance(nz["usd"], (int, float)) and not isinstance(nz["usd"], bool) and float(nz["usd"]) > remaining:
        print("normalizer estimate exceeds remaining cap")
        return 1

    run_normalizer = normalizer_runner or normalizer.main  # type: ignore[attr-defined]
    return int(
        run_normalizer(
            ["--k", "5", "--max-usd", _money(remaining), "--yes"],
            environ=env,
            results_dir=nz_dir,
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
