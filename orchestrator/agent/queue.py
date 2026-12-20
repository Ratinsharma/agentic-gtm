"""SQLite approval queue. Approve writes a file. Nothing is sent."""

from __future__ import annotations

import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from orchestrator.agent.errors import DraftError


def default_store_path() -> Path:
    return Path.home() / ".agentic-gtm" / "queue.db"


class DraftQueue:
    """Pending drafts a human can approve or reject.

    ``approve`` writes ``outbox/<id>.md``. The caller copies it. This class
    does not open a socket and does not talk to a CRM.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def enqueue(
        self,
        *,
        account_id: str,
        pack: str,
        body: str,
        writer_notice: str,
        trace_path: str,
        created_at: str,
    ) -> str:
        draft_id = uuid.uuid4().hex[:12]
        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO drafts (
                    id, account_id, pack, body, status, reason,
                    writer_notice, trace_path, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'pending', '', ?, ?, ?, ?)
                """,
                (
                    draft_id,
                    account_id,
                    pack,
                    body,
                    writer_notice,
                    trace_path,
                    created_at,
                    created_at,
                ),
            )
        return draft_id

    def list_drafts(self) -> list[dict[str, str]]:
        with self._session() as conn:
            rows = conn.execute(
                """
                SELECT id, account_id, pack, status, created_at
                FROM drafts ORDER BY created_at DESC, id DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def show(self, draft_id: str) -> dict[str, str]:
        with self._session() as conn:
            row = conn.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
        if row is None:
            raise DraftError(f"unknown draft: {draft_id}")
        return {key: "" if value is None else str(value) for key, value in dict(row).items()}

    def approve(self, draft_id: str, outbox: Path, updated_at: str) -> Path:
        row = self.show(draft_id)
        if row["status"] != "pending":
            raise DraftError(f"draft {draft_id} is {row['status']}, not pending")
        dest_dir = Path(outbox)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{draft_id}.md"
        if dest.parent.resolve() != dest_dir.resolve():
            raise DraftError(f"unsafe draft id: {draft_id}")
        notice = row["writer_notice"]
        text = (
            f"<!-- {notice} -->\n"
            "<!-- Human copies this email. Nothing in this repository sends it. -->\n\n"
            f"{row['body']}\n"
        )
        dest.write_text(text, encoding="utf-8")
        self._set_status(draft_id, "approved", "", updated_at)
        return dest

    def reject(self, draft_id: str, reason: str, updated_at: str) -> None:
        if not isinstance(reason, str) or not reason.strip():
            raise DraftError("reject needs a reason")
        row = self.show(draft_id)
        if row["status"] != "pending":
            raise DraftError(f"draft {draft_id} is {row['status']}, not pending")
        self._set_status(draft_id, "rejected", reason.strip(), updated_at)

    def _set_status(self, draft_id: str, status: str, reason: str, updated_at: str) -> None:
        with self._session() as conn:
            conn.execute(
                "UPDATE drafts SET status = ?, reason = ?, updated_at = ? WHERE id = ?",
                (status, reason, updated_at, draft_id),
            )

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS drafts (
                id TEXT PRIMARY KEY,
                account_id TEXT NOT NULL,
                pack TEXT NOT NULL,
                body TEXT NOT NULL,
                status TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                writer_notice TEXT NOT NULL,
                trace_path TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        return conn
