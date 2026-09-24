"""Small pilot persistence layer with an in-memory test mode and optional Postgres."""
from __future__ import annotations

import copy
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any

try:
    import asyncpg
except ImportError:
    asyncpg = None


class PilotStore:
    def __init__(self, database_url: str | None = None):
        self.database_url = database_url or os.environ.get("DATABASE_URL")
        self.retention_days = max(int(os.environ.get("PILOT_RETENTION_DAYS", "30")), 1)
        self.pool: Any = None
        self.memory: dict[str, dict[str, dict[str, Any]]] = {}

    async def start(self) -> None:
        if not self.database_url:
            return
        if asyncpg is None:
            raise RuntimeError("DATABASE_URL requires asyncpg")
        self.pool = await asyncpg.create_pool(self.database_url, min_size=1, max_size=5)
        await self.pool.execute(
            """
            CREATE TABLE IF NOT EXISTS pilot_runs (
                run_id UUID PRIMARY KEY,
                email TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL,
                payload JSONB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pilot_feedback (
                feedback_id UUID PRIMARY KEY,
                run_id UUID NOT NULL REFERENCES pilot_runs(run_id) ON DELETE CASCADE,
                email TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL,
                payload JSONB NOT NULL
            );
            """
        )
        await self.purge_expired()

    async def purge_expired(self) -> None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.retention_days)
        if self.pool is not None:
            await self.pool.execute(
                "DELETE FROM pilot_runs WHERE created_at < $1", cutoff
            )
            return
        for records in self.memory.values():
            for run_id in list(records):
                created_at = datetime.fromisoformat(records[run_id]["created_at"])
                if created_at < cutoff:
                    del records[run_id]

    async def close(self) -> None:
        if self.pool is not None:
            await self.pool.close()
            self.pool = None

    async def save_run(self, email: str, payload: dict[str, Any]) -> None:
        normalized_email = email.casefold()
        run_id = payload["run_id"]
        now = datetime.now(timezone.utc)
        if self.pool is not None:
            await self.pool.execute(
                "INSERT INTO pilot_runs(run_id, email, created_at, payload) "
                "VALUES($1, $2, $3, $4::jsonb)",
                run_id,
                normalized_email,
                now,
                json.dumps(payload),
            )
            return
        self.memory.setdefault(normalized_email, {})[run_id] = {
            "created_at": now.isoformat(),
            "payload": copy.deepcopy(payload),
        }

    async def get_run(self, email: str, run_id: str) -> dict[str, Any] | None:
        normalized_email = email.casefold()
        if self.pool is not None:
            row = await self.pool.fetchrow(
                "SELECT payload FROM pilot_runs WHERE run_id = $1 AND email = $2",
                run_id,
                normalized_email,
            )
            if row is None:
                return None
            payload = row["payload"]
            return dict(payload) if isinstance(payload, dict) else json.loads(payload)
        record = self.memory.get(normalized_email, {}).get(run_id)
        return copy.deepcopy(record["payload"]) if record else None

    async def list_runs(self, email: str, limit: int = 25) -> list[dict[str, Any]]:
        normalized_email = email.casefold()
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.retention_days)
        if self.pool is not None:
            rows = await self.pool.fetch(
                "SELECT payload FROM pilot_runs WHERE email = $1 "
                "AND created_at >= $2 ORDER BY created_at DESC LIMIT $3",
                normalized_email,
                cutoff,
                limit,
            )
            return [
                dict(row["payload"])
                if isinstance(row["payload"], dict)
                else json.loads(row["payload"])
                for row in rows
            ]
        records = sorted(
            [
                record
                for record in self.memory.get(normalized_email, {}).values()
                if datetime.fromisoformat(record["created_at"]) >= cutoff
            ],
            key=lambda record: record["created_at"],
            reverse=True,
        )
        return [copy.deepcopy(record["payload"]) for record in records[:limit]]

    async def save_feedback(
        self,
        email: str,
        run_id: str,
        payload: dict[str, Any],
    ) -> str:
        import uuid

        feedback_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        if self.pool is not None:
            await self.pool.execute(
                "INSERT INTO pilot_feedback(feedback_id, run_id, email, created_at, payload) "
                "VALUES($1, $2, $3, $4, $5::jsonb)",
                feedback_id,
                run_id,
                email.casefold(),
                now,
                json.dumps(payload),
            )
            return feedback_id
        run = self.memory.setdefault(email.casefold(), {}).get(run_id)
        if run is None:
            raise KeyError(run_id)
        run.setdefault("feedback", []).append(
            {
                "feedback_id": feedback_id,
                "created_at": now.isoformat(),
                "payload": copy.deepcopy(payload),
            }
        )
        return feedback_id

    async def delete_user(self, email: str) -> int:
        normalized_email = email.casefold()
        if self.pool is not None:
            result = await self.pool.execute(
                "DELETE FROM pilot_runs WHERE email = $1", normalized_email
            )
            return int(result.rsplit(" ", 1)[-1]) if " " in result else 0
        count = len(self.memory.pop(normalized_email, {}))
        return count
