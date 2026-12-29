"""One run, one SQLite file, one hash-chained audit log.

Each step commits its rows and its new state together. A kill rolls the
step back. Opening the file again and calling ``advance`` does not insert
a second copy of a committed step.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any

from orchestrator.agent.corpus import AccountError, load_account
from orchestrator.agent.research import research_local
from orchestrator.agent.writers import template_draft
from orchestrator.firewall import evaluate_draft, load_pack
from orchestrator.firewall.extract import extract_draft
from orchestrator.firewall.pack import PackError

STATES = (
    "queued",
    "researching",
    "drafting",
    "verifying",
    "awaiting_human",
    "approved",
    "rejected",
    "blocked",
    "failed",
)
_TERMINAL = frozenset({"approved", "rejected", "failed"})
_HOLD = frozenset({"awaiting_human", "blocked", *_TERMINAL})
_ZERO = "0" * 64


class GtmError(ValueError):
    """The run cannot take this step."""


class RunStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.fail_before_commit = False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._session() as conn:
            self._schema(conn)

    def start(self, account_id: str, pack_name: str, *, today: str | None = None) -> str:
        stamp = today or date.today().isoformat()
        with self._session() as conn:
            if conn.execute(
                "select 1 from suppression where account_id = ?", (account_id,)
            ).fetchone():
                raise GtmError("suppressed")
            open_run = conn.execute(
                "select id from run where account_id = ? and state not in ('approved','rejected','failed')",
                (account_id,),
            ).fetchone()
            if open_run is not None:
                return str(open_run["id"])
            try:
                account = load_account(account_id)
                pack = load_pack(pack_name)
            except (AccountError, PackError) as exc:
                raise GtmError(str(exc)) from exc
            run_id = uuid.uuid4().hex[:12]
            self._write(
                conn,
                "start",
                {"run_id": run_id, "account_id": account_id},
                lambda: self._insert_start(conn, run_id, account, pack_name, pack, stamp),
            )
            return run_id

    def state(self, run_id: str) -> str:
        with self._session() as conn:
            return self._state(conn, run_id)

    def advance(self, run_id: str) -> str:
        """Move one step. A paused store, or a run waiting on a person, stays put."""

        with self._session() as conn:
            if self._paused(conn):
                return self._state(conn, run_id)
            current = self._state(conn, run_id)
            if current in _HOLD:
                return current
            step = {
                "queued": self._research,
                "researching": self._draft,
                "drafting": self._verify,
            }[current]
            self._write(conn, current, {"run_id": run_id}, lambda: step(conn, run_id))
            return self._state(conn, run_id)

    def set_paused(self, paused: bool) -> None:
        with self._session() as conn:
            self._write(
                conn,
                "pause",
                {"paused": paused},
                lambda: conn.execute(
                    "insert into meta(key, value) values ('paused', ?) "
                    "on conflict(key) do update set value = excluded.value",
                    ("1" if paused else "0",),
                ),
            )

    def approve(self, run_id: str) -> str:
        return self._human(run_id, "approve", "", None)

    def reject(self, run_id: str, reason: str) -> str:
        if not reason.strip():
            raise GtmError("reject needs a reason")
        return self._human(run_id, "reject", reason.strip(), None)

    def snooze(self, run_id: str) -> str:
        return self._human(run_id, "snooze", "", None)

    def edit(self, run_id: str, text: str) -> str:
        if not text.strip():
            raise GtmError("edit needs text")
        return self._human(run_id, "edit", "", text)

    def override(self, run_id: str, reason: str) -> str:
        if not reason.strip():
            raise GtmError("override needs a typed reason")
        return self._human(run_id, "override", reason.strip(), None)

    def counts(self) -> dict[str, int]:
        queries = {
            "account": "select count(*) from account",
            "contact": "select count(*) from contact",
            "signal": "select count(*) from signal",
            "source": "select count(*) from source",
            "evidence": "select count(*) from evidence",
            "product_claim": "select count(*) from product_claim",
            "draft": "select count(*) from draft",
            "sentence": "select count(*) from sentence",
            "receipt": "select count(*) from receipt",
            "decision": "select count(*) from decision",
            "outcome": "select count(*) from outcome",
            "audit": "select count(*) from audit",
        }
        with self._session() as conn:
            return {name: int(conn.execute(sql).fetchone()[0]) for name, sql in queries.items()}

    def queue_facts(self) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
        """Read drafts waiting on a person, and the claims copied onto those runs."""
        with self._session() as conn:
            draft_rows = conn.execute(
                "select id, account_id, created_on, draft_text from run "
                "where state = 'awaiting_human'"
            ).fetchall()
            claim_rows = conn.execute(
                "select pc.claim_id, pc.owner, pc.expires, r.account_id, r.pack "
                "from product_claim pc join run r on r.id = pc.run_id"
            ).fetchall()
        drafts = [
            {
                "id": str(row["id"]),
                "account": str(row["account_id"]),
                "waiting_since": str(row["created_on"]),
                "state": "awaiting_human",
                "body": str(row["draft_text"] or ""),
            }
            for row in draft_rows
        ]
        packs: dict[str, Any] = {}
        claims: list[dict[str, str]] = []
        for row in claim_rows:
            pack_name = str(row["pack"])
            if pack_name not in packs:
                try:
                    packs[pack_name] = load_pack(pack_name)
                except PackError:
                    packs[pack_name] = None
            pack = packs[pack_name]
            text = str(row["claim_id"])
            source = ""
            if pack is not None:
                for claim in pack.claims:
                    if claim.id == row["claim_id"]:
                        text = claim.text
                        source = claim.source_url
                        break
            claims.append(
                {
                    "id": str(row["claim_id"]),
                    "owner": str(row["owner"]),
                    "expires": str(row["expires"]),
                    "text": text,
                    "account": str(row["account_id"]),
                    "source_url": source,
                }
            )
        return drafts, claims

    def fail(self, run_id: str, reason: str) -> str:
        """Stop the run. The current state is kept so ``resume`` can return to it."""
        if not reason.strip():
            raise GtmError("fail needs a reason")
        with self._session() as conn:
            current = self._state(conn, run_id)
            if current in {"approved", "rejected"}:
                raise GtmError("a finished run stays finished")

            def apply() -> None:
                if current != "failed":
                    conn.execute(
                        "insert into failure(run_id, resume_state, reason) values (?, ?, ?) "
                        "on conflict(run_id) do update set reason = excluded.reason",
                        (run_id, current, reason.strip()),
                    )
                    conn.execute("update run set state = 'failed' where id = ?", (run_id,))

            self._write(conn, "fail", {"run_id": run_id, "reason": reason.strip()}, apply)
            return self._state(conn, run_id)

    def resume(self, run_id: str) -> str:
        """Put a failed run back on the step it left. Inserts no second copy of that step."""
        with self._session() as conn:
            if self._state(conn, run_id) != "failed":
                raise GtmError("resume is only for a failed run")
            row = conn.execute(
                "select resume_state from failure where run_id = ?", (run_id,)
            ).fetchone()
            if row is None:
                raise GtmError("failed run has no step to resume")
            nxt = str(row["resume_state"])

            def apply() -> None:
                conn.execute("update run set state = ? where id = ?", (nxt, run_id))
                conn.execute("delete from failure where run_id = ?", (run_id,))

            self._write(conn, "resume", {"run_id": run_id, "state": nxt}, apply)
            return self._state(conn, run_id)

    def suppress(self, account_id: str, reason: str, *, today: str | None = None) -> None:
        if not reason.strip():
            raise GtmError("suppress needs a reason")
        stamp = today or date.today().isoformat()
        with self._session() as conn:
            self._write(
                conn,
                "suppress",
                {"account_id": account_id},
                lambda: conn.execute(
                    "insert into suppression(account_id, reason, created_on) values (?, ?, ?) "
                    "on conflict(account_id) do update set reason = excluded.reason",
                    (account_id, reason.strip(), stamp),
                ),
            )

    def suppressed_ids(self) -> set[str]:
        with self._session() as conn:
            rows = conn.execute("select account_id from suppression").fetchall()
        return {str(row["account_id"]) for row in rows}

    def export_account(self, account_id: str) -> dict[str, object]:
        with self._session() as conn:
            account = conn.execute("select * from account where id = ?", (account_id,)).fetchone()
            contacts = conn.execute(
                "select id, name, title from contact where account_id = ?", (account_id,)
            ).fetchall()
            runs = conn.execute(
                "select id, state, created_on from run where account_id = ?", (account_id,)
            ).fetchall()
        return {
            "account": dict(account) if account else None,
            "contacts": [dict(row) for row in contacts],
            "runs": [dict(row) for row in runs],
        }

    def delete_account(self, account_id: str) -> None:
        """Remove the account and its runs. The audit chain and the suppression row stay."""
        with self._session() as conn:
            run_ids = [
                str(row["id"])
                for row in conn.execute("select id from run where account_id = ?", (account_id,))
            ]

            def apply() -> None:
                for run_id in run_ids:
                    draft_ids = [
                        str(row["id"])
                        for row in conn.execute("select id from draft where run_id = ?", (run_id,))
                    ]
                    for draft_id in draft_ids:
                        conn.execute("delete from sentence where draft_id = ?", (draft_id,))
                        conn.execute("delete from receipt where draft_id = ?", (draft_id,))
                    conn.execute("delete from draft where run_id = ?", (run_id,))
                    conn.execute("delete from signal where run_id = ?", (run_id,))
                    conn.execute("delete from source where run_id = ?", (run_id,))
                    conn.execute("delete from evidence where run_id = ?", (run_id,))
                    conn.execute("delete from product_claim where run_id = ?", (run_id,))
                    conn.execute("delete from decision where run_id = ?", (run_id,))
                    conn.execute("delete from outcome where run_id = ?", (run_id,))
                    conn.execute("delete from failure where run_id = ?", (run_id,))
                    conn.execute("delete from run where id = ?", (run_id,))
                conn.execute("delete from contact where account_id = ?", (account_id,))
                conn.execute("delete from account where id = ?", (account_id,))

            self._write(conn, "delete", {"account_id": account_id}, apply)

    def retain(self, *, today: str, days: int) -> int:
        """Drop contacts on terminal runs older than ``days``. Audit and suppression stay."""
        if days < 0:
            raise GtmError("retention days must be zero or more")
        cutoff = date.fromisoformat(today).toordinal() - days
        with self._session() as conn:
            rows = conn.execute(
                "select id, created_on from run where state in ('approved', 'rejected', 'failed')"
            ).fetchall()
            old = [str(row["id"]) for row in rows if date.fromisoformat(str(row["created_on"])).toordinal() < cutoff]
            removed = 0

            def apply() -> None:
                nonlocal removed
                for run_id in old:
                    account_id = conn.execute(
                        "select account_id from run where id = ?", (run_id,)
                    ).fetchone()
                    if account_id is None:
                        continue
                    before = conn.execute(
                        "select count(*) from contact where account_id = ?",
                        (str(account_id["account_id"]),),
                    ).fetchone()[0]
                    conn.execute(
                        "delete from contact where account_id = ?",
                        (str(account_id["account_id"]),),
                    )
                    removed += int(before)

            self._write(conn, "retain", {"today": today, "days": days}, apply)
            return removed

    def backup(self, dest: Path) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._session() as conn:
            out = sqlite3.connect(dest)
            try:
                conn.backup(out)
            finally:
                out.close()

    def restore(self, src: Path) -> None:
        if not src.is_file():
            raise GtmError("backup file is missing")
        incoming = sqlite3.connect(src)
        try:
            with self._session() as conn:
                incoming.backup(conn)
        finally:
            incoming.close()

    def audit_ok(self) -> bool:
        with self._session() as conn:
            rows = conn.execute(
                "select prev_hash, kind, body, hash from audit order by id"
            ).fetchall()
        previous = _ZERO
        for row in rows:
            if row["prev_hash"] != previous:
                return False
            digest = _digest(previous, row["kind"], row["body"])
            if digest != row["hash"]:
                return False
            previous = digest
        return True

    def _human(self, run_id: str, action: str, reason: str, text: str | None) -> str:
        with self._session() as conn:
            if self._paused(conn):
                raise GtmError("paused")
            current = self._state(conn, run_id)

            def apply() -> None:
                self._apply_human(conn, run_id, current, action, reason, text)

            self._write(conn, action, {"run_id": run_id, "reason": reason}, apply)
            return self._state(conn, run_id)

    def _apply_human(
        self,
        conn: sqlite3.Connection,
        run_id: str,
        current: str,
        action: str,
        reason: str,
        text: str | None,
    ) -> None:
        if action == "snooze":
            if current != "awaiting_human":
                raise GtmError("snooze waits for a draft")
            self._decision(conn, run_id, "snooze", "")
            return
        if action == "reject":
            if current not in {"awaiting_human", "blocked"}:
                raise GtmError("reject waits for a draft")
            self._decision(conn, run_id, "reject", reason)
            self._outcome(conn, run_id, "rejected")
            conn.execute("update run set state = 'rejected' where id = ?", (run_id,))
            return
        if action == "override":
            if current != "blocked":
                raise GtmError("override is only for a block")
            self._decision(conn, run_id, "override", reason)
            self._outcome(conn, run_id, "approved")
            conn.execute("update run set state = 'approved' where id = ?", (run_id,))
            return
        if action == "edit":
            if current not in {"awaiting_human", "blocked"}:
                raise GtmError("edit waits for a draft")
            if text is None:
                raise GtmError("edit needs text")
            self._store_verification(conn, run_id, text, version=self._next_version(conn, run_id))
            status = conn.execute("select decision_status from run where id = ?", (run_id,)).fetchone()
            nxt = "awaiting_human" if status["decision_status"] == "SHIPPABLE" else "blocked"
            self._decision(conn, run_id, "edit", "")
            conn.execute("update run set state = ? where id = ?", (nxt, run_id))
            return
        if current != "awaiting_human":
            raise GtmError("approve waits for a shippable draft")
        self._decision(conn, run_id, "approve", "")
        self._outcome(conn, run_id, "approved")
        conn.execute("update run set state = 'approved' where id = ?", (run_id,))

    def _research(self, conn: sqlite3.Connection, run_id: str) -> None:
        account_id = self._account_id(conn, run_id)
        account = load_account(account_id)
        bundle = research_local(account)
        conn.execute(
            "insert or ignore into signal(id, run_id, kind, detail) values (?, ?, 'local-pages', ?)",
            (uuid.uuid4().hex[:12], run_id, str(len(account.pages))),
        )
        for page in account.pages:
            source_id = uuid.uuid4().hex[:12]
            conn.execute(
                "insert or ignore into source(id, run_id, url, fetched_on, content_hash) "
                "values (?, ?, ?, date('now'), ?)",
                (source_id, run_id, page.url, _sha(page.text)),
            )
        for fact in bundle.facts:
            conn.execute(
                "insert or ignore into evidence(id, run_id, url, quote, content_hash) "
                "values (?, ?, ?, ?, ?)",
                (uuid.uuid4().hex[:12], run_id, fact.source_url, fact.quote, fact.source_sha256),
            )
        conn.execute("update run set state = 'researching' where id = ?", (run_id,))

    def _draft(self, conn: sqlite3.Connection, run_id: str) -> None:
        account = load_account(self._account_id(conn, run_id))
        pack = load_pack(self._pack_name(conn, run_id))
        facts = research_local(account).facts
        text = template_draft(account, pack, facts)
        version = self._next_version(conn, run_id)
        conn.execute(
            "insert or ignore into draft(id, run_id, version, body) values (?, ?, ?, ?)",
            (uuid.uuid4().hex[:12], run_id, version, text),
        )
        conn.execute("update run set state = 'drafting', draft_text = ? where id = ?", (text, run_id))

    def _verify(self, conn: sqlite3.Connection, run_id: str) -> None:
        text = str(conn.execute("select draft_text from run where id = ?", (run_id,)).fetchone()["draft_text"])
        self._store_verification(conn, run_id, text, version=1)
        status = conn.execute("select decision_status from run where id = ?", (run_id,)).fetchone()
        nxt = "awaiting_human" if status["decision_status"] == "SHIPPABLE" else "blocked"
        conn.execute("update run set state = ? where id = ?", (nxt, run_id))

    def _store_verification(self, conn: sqlite3.Connection, run_id: str, text: str, version: int) -> None:
        pack = load_pack(self._pack_name(conn, run_id))
        decision = evaluate_draft(text, pack)
        draft_id = uuid.uuid4().hex[:12]
        conn.execute(
            "insert or ignore into draft(id, run_id, version, body) values (?, ?, ?, ?)",
            (draft_id, run_id, version, text),
        )
        stored = conn.execute(
            "select id from draft where run_id = ? and version = ?",
            (run_id, version),
        ).fetchone()
        draft_id = str(stored["id"])
        for sentence in extract_draft(text, (pack.product,)):
            conn.execute(
                "insert or ignore into sentence(id, draft_id, text, start_index) values (?, ?, ?, ?)",
                (uuid.uuid4().hex[:12], draft_id, sentence.text, sentence.start),
            )
        for receipt in (*decision.receipts, *decision.blocked):
            conn.execute(
                "insert or ignore into receipt(id, draft_id, claim_text, verdict, reason, source_id) "
                "values (?, ?, ?, ?, ?, ?)",
                (
                    uuid.uuid4().hex[:12],
                    draft_id,
                    receipt.claim_text,
                    receipt.verdict.value,
                    receipt.reason,
                    receipt.source_id or "",
                ),
            )
        conn.execute(
            "update run set draft_text = ?, decision_status = ? where id = ?",
            (text, decision.status.value, run_id),
        )

    def _insert_start(self, conn: sqlite3.Connection, run_id: str, account: Any, pack_name: str, pack: Any, stamp: str) -> None:
        conn.execute(
            "insert or ignore into account(id, company, domain) values (?, ?, ?)",
            (account.id, account.company, account.domain),
        )
        conn.execute(
            "insert into contact(id, account_id, name, title) values (?, ?, ?, ?)",
            (uuid.uuid4().hex[:12], account.id, account.buyer_name, account.buyer_title),
        )
        conn.execute(
            "insert into run(id, account_id, pack, state, created_on) values (?, ?, ?, 'queued', ?)",
            (run_id, account.id, pack_name, stamp),
        )
        for claim in pack.claims:
            conn.execute(
                "insert into product_claim(id, run_id, claim_id, owner, expires) values (?, ?, ?, ?, ?)",
                (uuid.uuid4().hex[:12], run_id, claim.id, claim.owner, claim.expires),
            )

    def _write(self, conn: sqlite3.Connection, kind: str, payload: dict[str, object], work) -> None:
        body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        previous = conn.execute("select hash from audit order by id desc limit 1").fetchone()
        prev = str(previous["hash"]) if previous else _ZERO
        conn.execute("begin")
        try:
            work()
            conn.execute(
                "insert into audit(prev_hash, kind, body, hash) values (?, ?, ?, ?)",
                (prev, kind, body, _digest(prev, kind, body)),
            )
            if self.fail_before_commit:
                raise RuntimeError("killed")
            conn.execute("commit")
        except Exception:
            conn.execute("rollback")
            raise

    def _decision(self, conn: sqlite3.Connection, run_id: str, action: str, reason: str) -> None:
        conn.execute(
            "insert into decision(id, run_id, action, reason) values (?, ?, ?, ?)",
            (uuid.uuid4().hex[:12], run_id, action, reason),
        )

    def _outcome(self, conn: sqlite3.Connection, run_id: str, status: str) -> None:
        conn.execute(
            "insert into outcome(id, run_id, status) values (?, ?, ?)",
            (uuid.uuid4().hex[:12], run_id, status),
        )

    def _next_version(self, conn: sqlite3.Connection, run_id: str) -> int:
        row = conn.execute("select coalesce(max(version), 0) from draft where run_id = ?", (run_id,)).fetchone()
        return int(row[0]) + 1

    def _account_id(self, conn: sqlite3.Connection, run_id: str) -> str:
        row = conn.execute("select account_id from run where id = ?", (run_id,)).fetchone()
        if row is None:
            raise GtmError(f"unknown run {run_id}")
        return str(row["account_id"])

    def _pack_name(self, conn: sqlite3.Connection, run_id: str) -> str:
        row = conn.execute("select pack from run where id = ?", (run_id,)).fetchone()
        if row is None:
            raise GtmError(f"unknown run {run_id}")
        return str(row["pack"])

    def _state(self, conn: sqlite3.Connection, run_id: str) -> str:
        row = conn.execute("select state from run where id = ?", (run_id,)).fetchone()
        if row is None:
            raise GtmError(f"unknown run {run_id}")
        return str(row["state"])

    def _paused(self, conn: sqlite3.Connection) -> bool:
        row = conn.execute("select value from meta where key = 'paused'").fetchone()
        return row is not None and row["value"] == "1"

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.isolation_level = None
        conn.execute("pragma foreign_keys = on")
        return conn

    def _schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            create table if not exists meta (key text primary key, value text not null);
            create table if not exists account (
              id text primary key, company text not null, domain text not null
            );
            create table if not exists contact (
              id text primary key, account_id text not null, name text not null, title text not null
            );
            create table if not exists signal (
              id text primary key, run_id text not null, kind text not null, detail text not null,
              unique(run_id, kind)
            );
            create table if not exists source (
              id text primary key, run_id text not null, url text not null,
              fetched_on text not null, content_hash text not null, unique(run_id, url)
            );
            create table if not exists evidence (
              id text primary key, run_id text not null, url text not null,
              quote text not null, content_hash text not null, unique(run_id, url, quote)
            );
            create table if not exists product_claim (
              id text primary key, run_id text not null, claim_id text not null,
              owner text not null, expires text not null, unique(run_id, claim_id)
            );
            create table if not exists run (
              id text primary key, account_id text not null, pack text not null,
              state text not null, created_on text not null, draft_text text, decision_status text
            );
            create table if not exists draft (
              id text primary key, run_id text not null, version integer not null,
              body text not null, unique(run_id, version)
            );
            create table if not exists sentence (
              id text primary key, draft_id text not null, text text not null,
              start_index integer not null, unique(draft_id, start_index)
            );
            create table if not exists receipt (
              id text primary key, draft_id text not null, claim_text text not null,
              verdict text not null, reason text not null, source_id text not null,
              unique(draft_id, claim_text, verdict)
            );
            create table if not exists decision (
              id text primary key, run_id text not null, action text not null, reason text not null
            );
            create table if not exists outcome (
              id text primary key, run_id text not null, status text not null
            );
            create table if not exists audit (
              id integer primary key autoincrement, prev_hash text not null,
              kind text not null, body text not null, hash text not null
            );
            create table if not exists failure (
              run_id text primary key, resume_state text not null, reason text not null
            );
            create table if not exists suppression (
              account_id text primary key, reason text not null, created_on text not null
            );
            """
        )


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _digest(previous: str, kind: str, body: str) -> str:
    raw = f"{previous}\n{kind}\n{body}".encode()
    return hashlib.sha256(raw).hexdigest()
