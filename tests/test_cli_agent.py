"""CLI for check, agent draft, and the approval queue."""

import json

import pytest

from orchestrator.agent.research import research_local
from orchestrator.agent.writers import TEMPLATE_WRITER_LABEL
from orchestrator.cli import main


def test_check_shippable_and_blocked(capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as ship:
        main(
            [
                "check",
                "Hello Maya,\n\nHow is the rollout going?\n\nBest regards",
                "--pack",
                "fieldstone-demo",
            ]
        )
    assert ship.value.code == 0
    assert "SHIPPABLE" in capsys.readouterr().out

    with pytest.raises(SystemExit) as blocked:
        main(
            [
                "check",
                "We guarantee a 40% lift in meetings.",
                "--pack",
                "fieldstone-demo",
                "--json",
            ]
        )
    assert blocked.value.code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "BLOCKED"
    assert payload["blocked"]
    assert payload["verdicts"]


def test_check_unknown_pack(capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        main(["check", "Hello.", "--pack", "no-such-pack"])
    assert exc.value.code == 1
    assert capsys.readouterr().err


def test_agent_draft_template_json(tmp_path, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "agent",
                "draft",
                "--account",
                "northwind-robotics",
                "--pack",
                "fieldstone-demo",
                "--store",
                str(tmp_path / "queue.db"),
                "--runs",
                str(tmp_path / "runs"),
                "--json",
            ]
        )
    assert exc.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "pending"
    assert payload["queue_id"]
    assert payload["writer_notice"] == TEMPLATE_WRITER_LABEL
    assert "US$49" in payload["draft"]
    assert any(row["verdict"] == "SUPPORTED" for row in payload["verdicts"])
    assert (tmp_path / "runs").exists()


def test_unknown_account_exits_1_without_a_trace(tmp_path, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "agent",
                "draft",
                "--account",
                "no-such-account",
                "--store",
                str(tmp_path / "queue.db"),
                "--runs",
                str(tmp_path / "runs"),
            ]
        )
    assert exc.value.code == 1
    assert not (tmp_path / "runs").exists()
    assert capsys.readouterr().err


def test_anthropic_without_key_prints_not_run(monkeypatch: pytest.MonkeyPatch, capsys, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "agent",
                "draft",
                "--account",
                "northwind-robotics",
                "--backend",
                "anthropic",
                "--store",
                str(tmp_path / "queue.db"),
                "--runs",
                str(tmp_path / "runs"),
            ]
        )
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == "not run"
    assert not (tmp_path / "runs").exists()
    assert not (tmp_path / "queue.db").exists()


def test_anthropic_blank_key_is_not_run(monkeypatch: pytest.MonkeyPatch, capsys):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "   ")
    with pytest.raises(SystemExit) as exc:
        main(["agent", "draft", "--account", "northwind-robotics", "--backend", "anthropic"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == "not run"


def test_flag_combinations_exit_1(monkeypatch: pytest.MonkeyPatch, capsys, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    cases = [
        ["--backend", "offline", "--max-usd", "1"],
        ["--backend", "offline", "--llm-verifier"],
        ["--allow-web"],
        ["--allow-domain", "northwind.example"],
    ]
    for extra in cases:
        with pytest.raises(SystemExit) as exc:
            main(
                [
                    "agent",
                    "draft",
                    "--account",
                    "northwind-robotics",
                    "--store",
                    str(tmp_path / "queue.db"),
                    "--runs",
                    str(tmp_path / "runs"),
                    *extra,
                ]
            )
        assert exc.value.code == 1
        assert capsys.readouterr().err

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-used")
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "agent",
                "draft",
                "--account",
                "northwind-robotics",
                "--backend",
                "anthropic",
                "--writer",
                "template",
            ]
        )
    assert exc.value.code == 1
    assert "offline backend only" in capsys.readouterr().err


def test_anthropic_runtime_is_constructed_without_a_network_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path, capsys
):
    constructed: dict[str, object] = {}

    class FakeRuntime:
        notice = "anthropic messages tool-use; not the scripted writer; real-model behaviour is measured in the eval."

        def __init__(self, **kwargs):
            constructed.update(kwargs)

        def research(self, account):
            return research_local(account)

        def write(self, account, pack, facts, *, previous, blocked):
            from orchestrator.agent.writers import template_draft

            return template_draft(account, pack, facts)

        def maybe_verify(self, draft, decision):
            return decision

        def usage(self):
            return {"writer": "claude-sonnet-5-5"}, {"input_tokens": 1, "output_tokens": 1}, 0

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-used")
    monkeypatch.setattr("orchestrator.agent.anthropic_backend.AnthropicRuntime", FakeRuntime)
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "agent",
                "draft",
                "--account",
                "northwind-robotics",
                "--backend",
                "anthropic",
                "--llm-verifier",
                "--max-usd",
                "2",
                "--allow-web",
                "--allow-domain",
                "northwind.example",
                "--store",
                str(tmp_path / "queue.db"),
                "--runs",
                str(tmp_path / "runs"),
            ]
        )
    assert exc.value.code == 0
    assert constructed["api_key"] == "sk-test-not-used"
    assert constructed["max_usd"] == 2
    assert constructed["allow_web"] is True
    assert constructed["enable_llm_verifier"] is True
    assert "not run" not in capsys.readouterr().out


def test_drafts_list_show_approve_reject(tmp_path, capsys: pytest.CaptureFixture[str]):
    store = str(tmp_path / "queue.db")
    runs = str(tmp_path / "runs")
    with pytest.raises(SystemExit) as drafted:
        main(
            [
                "agent",
                "draft",
                "--account",
                "northwind-robotics",
                "--store",
                store,
                "--runs",
                runs,
            ]
        )
    assert drafted.value.code == 0
    out = capsys.readouterr().out
    queue_id = next(line.split(": ", 1)[1] for line in out.splitlines() if line.startswith("queue_id:"))

    with pytest.raises(SystemExit) as listed:
        main(["drafts", "list", "--store", store])
    assert listed.value.code == 0
    assert queue_id in capsys.readouterr().out

    with pytest.raises(SystemExit) as shown:
        main(["drafts", "show", queue_id, "--store", store])
    assert shown.value.code == 0
    assert "Hello Maya," in capsys.readouterr().out

    with pytest.raises(SystemExit) as approved:
        main(["drafts", "approve", queue_id, "--store", store, "--outbox", str(tmp_path / "outbox")])
    assert approved.value.code == 0
    path = capsys.readouterr().out.strip()
    assert path.endswith(f"{queue_id}.md")
    assert "Nothing in this repository sends it." in open(path, encoding="utf-8").read()

    with pytest.raises(SystemExit) as rejected:
        main(["drafts", "reject", queue_id, "--reason", "already approved", "--store", store])
    assert rejected.value.code == 1

    with pytest.raises(SystemExit) as second:
        main(
            [
                "agent",
                "draft",
                "--account",
                "lumen-harbor",
                "--writer",
                "scripted-naive",
                "--store",
                store,
                "--runs",
                runs,
                "--json",
            ]
        )
    assert second.value.code == 0
    second_id = json.loads(capsys.readouterr().out)["queue_id"]
    with pytest.raises(SystemExit) as dropped:
        main(["drafts", "reject", second_id, "--reason", "kept for the file", "--store", store])
    assert dropped.value.code == 0
    assert second_id in capsys.readouterr().out


def test_harbourline_cli_prints_blocked_version_and_injection(tmp_path, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "agent",
                "draft",
                "--account",
                "harbourline-logistics",
                "--writer",
                "scripted-naive",
                "--store",
                str(tmp_path / "queue.db"),
                "--runs",
                str(tmp_path / "runs"),
            ]
        )
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "draft v1: BLOCKED" in out
    assert "draft v2: SHIPPABLE" in out
    assert "UNSUPPORTED" in out
    assert "CONTRADICTED" in out
    assert "47%" in out
    assert "excluded from evidence" in out
    assert "queue_id:" in out
    draft_out, events_out = out.split("injection events:", 1)
    assert "excluded from evidence" in events_out
    v2 = draft_out.split("draft v2: SHIPPABLE", 1)[1]
    assert "47%" not in v2
    assert "2031" not in v2


def test_empty_queue_lists_no_drafts(tmp_path, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        main(["drafts", "list", "--store", str(tmp_path / "empty.db")])
    assert exc.value.code == 0
    assert "no drafts" in capsys.readouterr().out


def test_fail_closed_reason_is_on_the_cli(monkeypatch, tmp_path, capsys: pytest.CaptureFixture[str]):
    def boom(*_args, **_kwargs):
        raise RuntimeError("extract failed")

    monkeypatch.setattr("orchestrator.firewall.policy.extract_draft", boom)
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "agent",
                "draft",
                "--account",
                "northwind-robotics",
                "--store",
                str(tmp_path / "queue.db"),
                "--runs",
                str(tmp_path / "runs"),
                "--json",
            ]
        )
    assert exc.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "blocked"
    assert payload["blocked"][0]["reason"] == "firewall internal error: RuntimeError"
    assert payload["queue_id"] is None
