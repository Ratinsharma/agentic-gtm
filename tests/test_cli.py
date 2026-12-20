"""CLI ask: local copilot, no network, exit codes 0 / 2 / 3."""
import json

import pytest

from orchestrator.cli import main

HIGH_RISK = "How do we know this AI system is not high-risk?"


def test_ask_prints_high_risk_card(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["ask", HIGH_RISK])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "objection_id: 2.1" in out
    assert "status: ready_for_ae_review" in out
    assert "The label does not decide it." in out
    assert "Sales enablement only; not legal advice." in out
    assert " | verified | " in out or " | unverified | " in out or " | contested | " in out


def test_ask_json_includes_sources_and_notice(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["ask", HIGH_RISK, "--json"])
    assert exc.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["classification"]["objection_id"] == "2.1"
    assert payload["clarification"] is None
    assert payload["legal_notice"].startswith("Sales enablement only; not legal advice.")
    assert payload["sources"]
    assert payload["sources"][0]["verification"] in {"verified", "unverified", "contested"}


def test_ask_spoken_channel_omits_written_block(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["ask", HIGH_RISK, "--channel", "spoken"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "\nspoken:\n" in out
    assert "\nwritten:\n" not in out
    assert "The label does not decide it." in out


def test_ask_clarify_exits_2(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["ask", "Tell me about security"])
    assert exc.value.code == 2
    out = capsys.readouterr().out
    assert "reason: weak_match" in out
    assert "candidates:" in out
    assert " | " in out


def test_ask_unsupported_exits_3_with_categories(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["ask", "What is your price?", "--json"])
    assert exc.value.code == 3
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "unsupported"
    assert "No approved objection card matched" in payload["message"]
    assert "2.1" in payload["categories"]


def test_reserved_subcommand_exits_1(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["mcp"])
    assert exc.value.code == 1
    assert "not available yet" in capsys.readouterr().err


def test_eval_lists_free_and_keyed_harnesses(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["eval"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "firewall eval | needs key | Not yet run" in out
    assert "held-out router | free | " in out
    assert "wrong-card 0" in out
    assert "llm normalizer | needs key | Not yet run" in out


def test_ask_without_objection_exits_2():
    with pytest.raises(SystemExit) as exc:
        main(["ask"])
    assert exc.value.code == 2
