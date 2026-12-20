"""Approval queue. Approve writes a file. Nothing is sent."""

import sqlite3
from pathlib import Path

import pytest

from orchestrator.agent.errors import DraftError
from orchestrator.agent.queue import DraftQueue, default_store_path


def _queue(tmp_path: Path) -> tuple[DraftQueue, str]:
    queue = DraftQueue(tmp_path / "queue.db")
    draft_id = queue.enqueue(
        account_id="northwind-robotics",
        pack="fieldstone-demo",
        body="Hello Maya,\n\nBest regards",
        writer_notice="template writer for demonstration, not a model; real-model behaviour is measured in the eval.",
        trace_path="runs/run-1/trace.json",
        created_at="2026-12-20T00:00:00+00:00",
    )
    return queue, draft_id


def test_default_store_path_does_not_create_a_file():
    path = default_store_path()
    existed = path.exists()
    again = default_store_path()
    assert again == path
    assert path.exists() is existed


def test_approve_writes_outbox_and_second_approve_fails(tmp_path: Path):
    queue, draft_id = _queue(tmp_path)
    listed = queue.list_drafts()
    assert listed[0]["id"] == draft_id
    assert listed[0]["status"] == "pending"
    dest = queue.approve(draft_id, tmp_path / "outbox", "2026-12-20T01:00:00+00:00")
    text = dest.read_text(encoding="utf-8")
    assert "Hello Maya," in text
    assert "Nothing in this repository sends it." in text
    assert "template writer for demonstration" in text
    assert queue.show(draft_id)["status"] == "approved"
    with pytest.raises(DraftError, match="not pending"):
        queue.approve(draft_id, tmp_path / "outbox", "2026-12-20T02:00:00+00:00")


def test_reject_requires_a_reason(tmp_path: Path):
    queue, draft_id = _queue(tmp_path)
    with pytest.raises(DraftError, match="reason"):
        queue.reject(draft_id, "   ", "2026-12-20T01:00:00+00:00")
    queue.reject(draft_id, "unsupported price", "2026-12-20T01:00:00+00:00")
    row = queue.show(draft_id)
    assert row["status"] == "rejected"
    assert row["reason"] == "unsupported price"
    with pytest.raises(DraftError, match="not pending"):
        queue.reject(draft_id, "again", "2026-12-20T02:00:00+00:00")


def test_unknown_draft_and_path_escape(tmp_path: Path):
    queue, _draft_id = _queue(tmp_path)
    with pytest.raises(DraftError, match="unknown draft"):
        queue.show("missing")
    with sqlite3.connect(tmp_path / "queue.db") as conn:
        conn.execute(
            """
            INSERT INTO drafts (
                id, account_id, pack, body, status, reason,
                writer_notice, trace_path, created_at, updated_at
            ) VALUES ('../evil', 'a', 'p', 'body', 'pending', '', 'notice', 't', 'c', 'c')
            """
        )
    with pytest.raises(DraftError, match="unsafe"):
        queue.approve("../evil", tmp_path / "outbox", "2026-12-20T01:00:00+00:00")
    assert not (tmp_path / "evil.md").exists()
