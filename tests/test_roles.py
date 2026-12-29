"""Model failures close the run. Resume does not duplicate the step."""

from pathlib import Path

import pytest

from orchestrator.gtm import GtmError, RunStore
from orchestrator.gtm.report import doctor_lines, section4
from orchestrator.gtm.roles import (
    Budget,
    FailingModel,
    HostedModel,
    ScriptedModel,
    read_traces,
    run_roles,
)


def _open(path: Path) -> tuple[RunStore, str]:
    store = RunStore(path)
    run_id = store.start("harbourline-logistics", "fieldstone-demo", today="2026-12-29")
    return store, run_id


def test_scripted_roles_log_zero_cost(tmp_path: Path):
    store, run_id = _open(tmp_path / "gtm.db")
    trace = tmp_path / "trace.jsonl"
    state = run_roles(
        store,
        run_id,
        ScriptedModel("scripted-extract", "extract", "quote"),
        ScriptedModel("scripted-writer", "write", "draft"),
        ScriptedModel("rules-verifier", "verify", "rules"),
        Budget(),
        trace,
    )
    assert state == "queued"
    rows = read_traces(trace)
    assert [row["role"] for row in rows] == ["extract", "write", "verify"]
    assert all(row["tokens"] == 0 and row["cost_usd"] == 0.0 and row["ok"] is True for row in rows)
    assert store.advance(run_id) == "researching"


def test_same_model_cannot_write_and_verify(tmp_path: Path):
    store, run_id = _open(tmp_path / "gtm.db")
    state = run_roles(
        store,
        run_id,
        ScriptedModel("scripted-extract", "extract"),
        ScriptedModel("one-model", "write"),
        ScriptedModel("one-model", "verify"),
        Budget(),
        tmp_path / "trace.jsonl",
    )
    assert state == "failed"
    assert store.resume(run_id) == "queued"
    assert store.counts()["evidence"] == 0


@pytest.mark.parametrize("kind", ["down", "timeout", "bad", "cost"])
def test_bad_model_fails_closed_and_resumes(tmp_path: Path, kind: str):
    store, run_id = _open(tmp_path / "gtm.db")
    before = store.counts()["evidence"]
    state = run_roles(
        store,
        run_id,
        ScriptedModel("scripted-extract", "extract"),
        FailingModel(kind),
        ScriptedModel("rules-verifier", "verify"),
        Budget(),
        tmp_path / "trace.jsonl",
    )
    assert state == "failed"
    assert store.counts()["evidence"] == before
    assert store.resume(run_id) == "queued"
    assert RunStore(tmp_path / "gtm.db").advance(run_id) == "researching"


def test_hosted_model_sends_nothing(tmp_path: Path):
    store, run_id = _open(tmp_path / "gtm.db")
    trace = tmp_path / "trace.jsonl"
    assert (
        run_roles(
            store,
            run_id,
            ScriptedModel("scripted-extract", "extract"),
            HostedModel("write"),
            ScriptedModel("rules-verifier", "verify"),
            Budget(),
            trace,
        )
        == "failed"
    )
    row = read_traces(trace)[-1]
    assert row["model"] == "hosted-off"
    assert row["ok"] is False


def test_export_delete_backup_and_suppress(tmp_path: Path):
    path = tmp_path / "gtm.db"
    store, run_id = _open(path)
    store.advance(run_id)
    exported = store.export_account("harbourline-logistics")
    assert exported["contacts"]
    copy = tmp_path / "backup.db"
    store.backup(copy)
    store.suppress("harbourline-logistics", "asked to stop", today="2026-12-29")
    store.delete_account("harbourline-logistics")
    assert store.export_account("harbourline-logistics")["account"] is None
    assert "harbourline-logistics" in store.suppressed_ids()
    assert store.audit_ok()
    with pytest.raises(GtmError):
        store.start("harbourline-logistics", "fieldstone-demo")
    restored = RunStore(tmp_path / "restored.db")
    restored.restore(copy)
    assert restored.export_account("harbourline-logistics")["account"] is not None


def test_retain_drops_old_contacts(tmp_path: Path):
    store, run_id = _open(tmp_path / "gtm.db")
    state = "queued"
    for _ in range(6):
        state = store.advance(run_id)
        if state in {"awaiting_human", "blocked", "failed"}:
            break
    if state == "awaiting_human":
        store.approve(run_id)
    else:
        store.override(run_id, "buyer confirmed offline")
    assert store.export_account("harbourline-logistics")["contacts"]
    assert store.retain(today="2026-12-31", days=1) >= 1
    assert store.export_account("harbourline-logistics")["contacts"] == []
    assert store.audit_ok()


def test_doctor_and_section4(tmp_path: Path):
    lines = doctor_lines(None)
    assert lines[0] == "send: no"
    assert "hosted: off" in lines
    assert "local-nli: disabled" in lines
    assert "pack: ok" in lines
    report = section4(Path(__file__).resolve().parents[1])
    assert report["false_pass_holdout_300"] == "not measured"
    assert report["false_block_holdout_200"] == "not measured"
    assert report["fresh_machine_to_first_draft"] == "not measured"
    assert report["sends_without_approval"] == 0
    off = report["dev_pack_model_off"]
    assert off["false_pass_k"] == 0 and off["false_pass_n"] == 178
    assert off["false_block_k"] == 100 and off["false_block_n"] == 102
    on = report["dev_pack_local_model"]
    assert on["false_pass_k"] == 1 and on["false_block_k"] == 9
    assert on["entail_min"] == 0.8
    assert on["shipping_default"] is True
    picked = report["dev_pack_picked_not_shipped"]
    assert picked["false_pass_k"] == 1 and picked["false_block_k"] == 6
    assert picked["entail_min"] == 0.5
    assert picked["shipping_default"] is False
    out = tmp_path / "section4.json"
    from orchestrator.cli import main

    with pytest.raises(SystemExit) as exc:
        main(["report", "--out", str(out)])
    assert exc.value.code == 0
    assert "not measured" in out.read_text(encoding="utf-8")


def test_doctor_blocks_when_the_default_model_is_missing(monkeypatch, tmp_path: Path):
    from orchestrator.firewall.entailment import SETUP_COMMAND, reset_model_cache

    monkeypatch.delenv("AGTM_NLI_DISABLE", raising=False)
    monkeypatch.delenv("AGTM_NLI_MODEL", raising=False)
    monkeypatch.delenv("AGTM_NLI_DIR", raising=False)
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    reset_model_cache()
    try:
        lines = doctor_lines(None)
        nli = next(line for line in lines if line.startswith("local-nli:"))
        assert nli.startswith("local-nli: blocked")
        assert "local entailment model is missing" in nli
        assert SETUP_COMMAND in nli
        assert "local-nli: off" not in lines
    finally:
        reset_model_cache()
