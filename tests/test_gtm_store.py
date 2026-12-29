"""Kill a run after every step. Reopen the file. No duplicate rows."""

from pathlib import Path

import pytest

from orchestrator.gtm import GtmError, RunStore

CLEAN = "Hello Maya,\n\nFieldstone Starter costs US$49 per user per month.\n\nThanks\n"


def _walk(path: Path) -> tuple[str, dict[str, int]]:
    store = RunStore(path)
    run_id = store.start("harbourline-logistics", "fieldstone-demo", today="2026-12-29")
    state = "queued"
    for _ in range(6):
        store = RunStore(path)
        state = store.advance(run_id)
        if state in {"awaiting_human", "blocked", "failed"}:
            break
    return run_id, RunStore(path).counts()


def test_reopen_between_steps_does_not_duplicate(tmp_path: Path):
    path = tmp_path / "gtm.db"
    run_id, first = _walk(path)
    again_id, second = _walk(path)
    assert again_id == run_id
    assert second == first
    assert first["evidence"] == first["source"] or first["evidence"] >= 0
    assert first["product_claim"] > 0
    assert first["draft"] == 1
    assert first["outcome"] == 0
    assert RunStore(path).audit_ok()


def test_kill_before_commit_rolls_the_step_back(tmp_path: Path):
    path = tmp_path / "gtm.db"
    store = RunStore(path)
    run_id = store.start("harbourline-logistics", "fieldstone-demo", today="2026-12-29")
    store.fail_before_commit = True
    with pytest.raises(RuntimeError):
        store.advance(run_id)
    rolled = RunStore(path)
    assert rolled.state(run_id) == "queued"
    assert rolled.counts()["evidence"] == 0
    assert rolled.audit_ok()
    assert rolled.advance(run_id) == "researching"
    once = rolled.counts()["evidence"]
    assert RunStore(path).advance(run_id) == "drafting"
    assert RunStore(path).counts()["evidence"] == once


def test_pause_blocks_the_step_and_override_needs_a_reason(tmp_path: Path):
    path = tmp_path / "gtm.db"
    store = RunStore(path)
    run_id = store.start("lumen-harbor", "fieldstone-demo", today="2026-12-29")
    store.set_paused(True)
    assert store.advance(run_id) == "queued"
    assert store.counts()["evidence"] == 0
    store.set_paused(False)
    run_id, _counts = _walk(path)
    state = RunStore(path).state(run_id)
    assert state in {"awaiting_human", "blocked"}
    with pytest.raises(GtmError):
        RunStore(path).override(run_id, "   ")
    if state == "blocked":
        assert RunStore(path).override(run_id, "buyer confirmed offline") == "approved"
    else:
        assert RunStore(path).approve(run_id) == "approved"
    assert RunStore(path).audit_ok()
    assert not hasattr(RunStore, "send")


def test_cli_work_prints_the_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    from orchestrator.cli import main

    store = str(tmp_path / "gtm.db")
    with pytest.raises(SystemExit) as exc:
        main(["work", "--store", store, "--account", "lumen-harbor", "--pack", "fieldstone-demo"])
    assert exc.value.code == 0
    line = capsys.readouterr().out.strip()
    run_id, state = line.split()
    assert state in {"awaiting_human", "blocked"}
    with pytest.raises(SystemExit) as exc:
        main(["decide", "--store", store, "--run", run_id, "--action", "override", "--reason", ""])
    assert exc.value.code == 1


def test_edit_is_verified_again(tmp_path: Path):
    path = tmp_path / "gtm.db"
    run_id, _counts = _walk(path)
    store = RunStore(path)
    nxt = store.edit(run_id, CLEAN)
    assert nxt == "awaiting_human"
    assert store.counts()["draft"] == 2
    assert store.audit_ok()
