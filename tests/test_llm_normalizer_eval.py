"""LLM normalizer eval: fake client, temp dir, no network, no repo results."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from orchestrator.measured import NORMALIZER_RESULTS
from orchestrator.objection_copilot.service import ObjectionCopilot

REPO = Path(__file__).resolve().parents[1]
HARNESS = REPO / "benchmarks" / "objection-copilot" / "llm_normalizer_eval.py"
HIGH_RISK = "How do we know this AI system is not high-risk?"


def _load():
    spec = importlib.util.spec_from_file_location("llm_normalizer_eval_for_test", HARNESS)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Client:
    def __init__(self, label: str) -> None:
        self.label = label
        self.bodies: list[dict] = []

    def complete(self, body: dict) -> dict:
        self.bodies.append(body)
        text = body["messages"][0]["content"]
        chosen = self.label
        if self.label == "scripted":
            chosen = "2.1" if "high-risk" in text else "none"
        return {
            "text": json.dumps({"objection_id": chosen}),
            "input_tokens": 12,
            "output_tokens": 4,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        }


def _write_corpus(path: Path, module, items: list[dict]) -> None:
    payload = {
        "authored_by": "test",
        "items": items,
        "sha256": module.items_sha256(items),
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def _items() -> list[dict]:
    return [
        {
            "gold_category": "Risk Classification",
            "gold_objection_id": "2.1",
            "item_id": "in-1",
            "scope": "in_scope",
            "text": HIGH_RISK,
        },
        {
            "gold_category": "",
            "gold_objection_id": "",
            "item_id": "out-1",
            "scope": "out_of_scope",
            "text": "What is the weather in the park today?",
        },
    ]


def test_schema_excludes_gold_and_constrains_enum() -> None:
    module = _load()
    body = module.build_request(HIGH_RISK)
    blob = json.dumps(body)
    assert "gold_" not in blob
    assert "class_override" not in blob
    enum = body["output_config"]["format"]["schema"]["properties"]["objection_id"]["enum"]
    assert "none" in enum
    assert "2.1" in enum
    assert body["model"] == "claude-haiku-5-5"
    assert body["temperature"] == 0


def test_override_is_the_only_path_into_the_service() -> None:
    module = _load()
    routed = module.apply_prediction(HIGH_RISK, "1.1", ObjectionCopilot())
    assert routed == {"outcome": "route", "objection_id": "1.1", "match_method": "override"}

    class Exploding(ObjectionCopilot):
        def respond(self, request):  # type: ignore[no-untyped-def]
            raise AssertionError("none must not call the service")

    assert module.apply_prediction(HIGH_RISK, "none", Exploding())["outcome"] == "refuse"
    assert module.apply_prediction(HIGH_RISK, "not-an-id", ObjectionCopilot())["outcome"] == "invalid"


def test_pass_5_requires_every_repeat(tmp_path: Path) -> None:
    module = _load()
    corpus = tmp_path / "corpus.json"
    _write_corpus(corpus, module, _items())
    out = tmp_path / "out"
    client = _Client("scripted")
    code = module.main(
        ["--k", "5", "--max-usd", "5", "--yes", "--date", "2026-12-20"],
        environ={"ANTHROPIC_API_KEY": "test-key"},
        client_factory=lambda _key: client,
        corpus_path=corpus,
        results_dir=out,
        git_sha="abc1234",
        git_dirty=False,
    )
    assert code == 0
    written = list(out.glob("*.json"))
    assert len(written) == 1
    payload = json.loads(written[0].read_text(encoding="utf-8"))
    metrics = payload["metrics"]
    assert metrics["top1"] == 1.0
    assert metrics["wrong_card_rate"] == 0.0
    assert metrics["negative_refusal_rate"] == 1.0
    assert metrics["pass_5"] == 1.0
    assert metrics["k"] == 5
    assert payload["model"] == "claude-haiku-5-5"
    assert all(row["match_method"] in {"", "override"} for row in payload["runs"])
    assert all(row["outcome"] != "route" or row["match_method"] == "override" for row in payload["runs"])
    blob = json.dumps(payload)
    assert HIGH_RISK not in blob
    assert "test-key" not in blob
    assert not list((REPO / NORMALIZER_RESULTS).glob("*.json"))
    assert client.bodies
    assert "gold_" not in json.dumps(client.bodies[0])


def test_wrong_override_is_not_keyword_routed(tmp_path: Path) -> None:
    module = _load()
    corpus = tmp_path / "corpus.json"
    _write_corpus(corpus, module, _items())
    out = tmp_path / "out"
    code = module.main(
        ["--k", "1", "--max-usd", "5", "--yes", "--date", "2026-12-20"],
        environ={"ANTHROPIC_API_KEY": "test-key"},
        client_factory=lambda _key: _Client("1.1"),
        corpus_path=corpus,
        results_dir=out,
        git_sha="abc1234",
        git_dirty=False,
    )
    assert code == 0
    payload = json.loads(next(out.glob("*.json")).read_text(encoding="utf-8"))
    in_scope = [row for row in payload["runs"] if row["scope"] == "in_scope"]
    assert in_scope[0]["objection_id"] == "1.1"
    assert in_scope[0]["match_method"] == "override"
    assert payload["metrics"]["wrong_card_rate"] == 1.0
    assert payload["metrics"]["pass_5"] == 0.0


def test_no_key_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    module = _load()
    called = {"n": 0}

    def factory(_key: str) -> object:
        called["n"] += 1
        raise AssertionError("client must not be built")

    code = module.main(
        ["--yes", "--max-usd", "5"],
        environ={},
        client_factory=factory,
        results_dir=tmp_path,
    )
    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "not run\n"
    assert not any(char.isdigit() for char in captured.out)
    assert called["n"] == 0
    assert list(tmp_path.iterdir()) == []


def test_refuses_without_yes_or_cap(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    module = _load()
    code = module.main(["--max-usd", "5"], environ={"ANTHROPIC_API_KEY": "test-key"}, results_dir=tmp_path)
    assert code == 2
    assert "refusing to call the model without --yes" in capsys.readouterr().out
    code = module.main(["--yes"], environ={"ANTHROPIC_API_KEY": "test-key"}, results_dir=tmp_path)
    assert code == 2
    assert "refusing to spend without --max-usd" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_over_cap_and_unknown_usage_write_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    module = _load()
    corpus = tmp_path / "corpus.json"
    _write_corpus(corpus, module, _items())
    out = tmp_path / "out"

    def factory(_key: str) -> object:
        raise AssertionError("client must not be built")

    code = module.main(
        ["--k", "1", "--max-usd", "0.0000001", "--yes"],
        environ={"ANTHROPIC_API_KEY": "test-key"},
        client_factory=factory,
        corpus_path=corpus,
        results_dir=out,
    )
    assert code == 1
    assert "estimate exceeds --max-usd" in capsys.readouterr().out
    assert not out.exists() or list(out.iterdir()) == []

    class Huge:
        def complete(self, body: dict) -> dict:
            return {
                "text": json.dumps({"objection_id": "none"}),
                "input_tokens": 50_000_000,
                "output_tokens": 1,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
            }

    code = module.main(
        ["--k", "1", "--max-usd", "1", "--yes", "--date", "2026-12-20"],
        environ={"ANTHROPIC_API_KEY": "test-key"},
        client_factory=lambda _key: Huge(),
        corpus_path=corpus,
        results_dir=out,
        git_sha="abc1234",
        git_dirty=False,
    )
    assert code == 1
    assert "spend exceeded --max-usd" in capsys.readouterr().out
    assert list(out.glob("*.json")) == []


def test_repo_results_dir_has_no_json() -> None:
    assert list((REPO / NORMALIZER_RESULTS).glob("*.json")) == []
