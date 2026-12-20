r"""Pilot persistence for the private Objection Copilot, with two interchangeable backends.

`PilotStore` runs in one of two modes:

* **memory** -- no `DATABASE_URL`. The default for tests, local dev and demos.
  Records live in `PilotStore.memory` and need no schema at all.
* **postgres** -- asyncpg (already a project dependency) when `DATABASE_URL` is set.

Both modes implement the same contract, so the memory tests describe the Postgres
behaviour too: identical retention cutoff, tenant isolation, `created_at`
representation, delete counts and `KeyError`/`PilotStoreConflictError` failures.
Database errors are never swallowed; they propagate to the caller.

Method contract
---------------
All methods are async. Emails are matched case-insensitively (`str.casefold()`).

| method | returns | notes |
| --- | --- | --- |
| `start()` | `None` | Idempotent. Opens the pool, applies migrations, purges expired rows. No-op in memory mode. |
| `close()` | `None` | Idempotent. Closes the pool and forgets it. |
| `ping()` | `bool` | `True` when the backend can serve a query. Memory mode is always `True`. |
| `apply_migrations()` | `int` | Applies pending schema migrations, returns how many were applied. Idempotent, and safe to run from several instances at once (advisory lock). |
| `required_sql` | `tuple[str, ...]` | Every schema statement in order, for integrators that manage the schema outside the app. All statements are idempotent, so the in-app migrator is a no-op afterwards. |
| `save_run(email, payload)` | `dict` | Upserts a run. `payload` must contain `run_id` (str or `uuid.UUID`, else `KeyError`). The returned dict is the stored payload: a deep copy of the input plus a UTC ISO-8601 `created_at`, and is byte-for-byte what `get_run`/`list_runs` return later. |
| `get_run(email, run_id)` | `dict \| None` | Retention-aware. `None` when the run is missing, owned by another tenant, or older than `PILOT_RETENTION_DAYS`. An unparseable `run_id` is "not found", never an error, so routes can answer 404. |
| `list_runs(email, limit=25)` | `list[dict]` | Retention-aware, newest first, same payload objects as `get_run`. `limit` is clamped to `1..MAX_LIST_LIMIT`. |
| `save_feedback(email, run_id, payload)` | `str` | Returns the new `feedback_id` as a string (routes put it in JSON). Raises `KeyError` when the parent run is missing, other-tenant, or expired. |
| `list_feedback(email, limit=50)` | `list[dict]` | Newest first. Each item is `{"feedback_id", "run_id", "created_at", "payload"}`. Only feedback whose parent run is inside the retention window is visible. |
| `delete_run(email, run_id)` | `int` | `1` when a run was deleted, `0` when it was not there or belongs to another tenant. Feedback is removed by `ON DELETE CASCADE`. Deletion is physical, so it is not filtered by retention. |
| `delete_user(email)` | `int` | Number of runs deleted (feedback cascades). Removes any stray feedback rows for the email too. |
| `purge_expired()` | `int` | Number of runs deleted because they fell out of the retention window. Works in both backends. |
| `run_maintenance_once()` | `MaintenanceReport` | One idempotent maintenance pass, intended to be called from a background task. The store does not own scheduling. |

`run_id` and `feedback_id` are `uuid.UUID` in the SQL layer: str values are
converted before binding, so Postgres always receives a typed uuid rather than a
text literal. `payload` is bound as a JSON string into a `::jsonb` parameter, so
asyncpg sends text and Postgres parses it into a real JSON document; the column
stays queryable (`payload->>'run_id'`). `_as_payload` still decodes both that and
the double-encoded rows written by earlier versions.

Schema and migrations
---------------------
The schema is versioned in `pilot_schema_migrations` and advanced by the
additive `MIGRATIONS` tuple below -- not by `CREATE TABLE IF NOT EXISTS` at boot.
`start()` calls `apply_migrations()` inside a transaction, so a failure leaves no
half-applied version behind. Migration 1 reproduces the legacy tables (idempotent,
so databases created by the old boot-time DDL are adopted as-is); migration 2 adds
the query indexes.

Integrator notes:

* To manage the schema yourself, apply `PilotStore().required_sql` (or
  `MIGRATIONS`) with your own migration tool. The in-app migrator then finds every
  version applied and does nothing.
* To schedule retention, wrap the store in a background task of your choosing::

      async def maintenance(store: PilotStore, interval: float) -> None:
          while True:
              await asyncio.sleep(interval)
              report = await store.run_maintenance_once()
              log.info("pilot maintenance purged %s run(s)", report.purged_runs)

* To expose a health signal, call `await store.ping()` and surface `is_postgres`
  to distinguish a memory store from a real database.
"""
from __future__ import annotations

import copy
import json
import os
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol, runtime_checkable

try:
    import asyncpg
except ImportError:  # pragma: no cover - asyncpg is a declared runtime dependency
    asyncpg = None  # type: ignore[assignment]

__all__ = [
    "MIGRATIONS",
    "SCHEMA_VERSION",
    "MaintenanceReport",
    "Migration",
    "PilotStore",
    "PilotStoreConflictError",
    "PilotStoreProtocol",
]

MAX_LIST_LIMIT = 200

# A reservation older than this is treated as abandoned by a crashed or killed
# process, so a later retry can take the key over instead of waiting forever.
IDEMPOTENCY_CLAIM_TTL_SECONDS = 120

# Arbitrary but fixed: serialises migrations between instances of the same app.
MIGRATION_LOCK_KEY = 4_142_355_001


class PilotStoreConflictError(RuntimeError):
    """A run_id is already owned by a different account, so the write was refused."""


@dataclass(frozen=True)
class Migration:
    """One additive schema migration, applied in ascending `version` order."""

    version: int
    name: str
    statements: tuple[str, ...]


@dataclass(frozen=True)
class MaintenanceReport:
    """Result of one `run_maintenance_once()` pass."""

    purged_runs: int
    retention_days: int


MIGRATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS pilot_schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL
)
""".strip()

# Migration 1 reproduces the tables the previous boot-time DDL created, so
# existing databases are adopted instead of rebuilt.
MIGRATION_BASE_TABLES = Migration(
    version=1,
    name="base_tables",
    statements=(
        """
CREATE TABLE IF NOT EXISTS pilot_runs (
    run_id UUID PRIMARY KEY,
    email TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
)
""".strip(),
        """
CREATE TABLE IF NOT EXISTS pilot_feedback (
    feedback_id UUID PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES pilot_runs(run_id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
)
""".strip(),
    ),
)

# Migration 2 is purely additive: the two indexes the read paths depend on.
MIGRATION_INDEXES = Migration(
    version=2,
    name="query_indexes",
    statements=(
        "CREATE INDEX IF NOT EXISTS pilot_runs_email_created_at_idx "
        "ON pilot_runs (email, created_at DESC)",
        "CREATE INDEX IF NOT EXISTS pilot_feedback_run_id_idx ON pilot_feedback (run_id)",
    ),
)

MIGRATION_IDEMPOTENCY = Migration(
    version=3,
    name="idempotency_keys",
    statements=(
        """
CREATE TABLE IF NOT EXISTS pilot_idempotency (
    email TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    run_id UUID REFERENCES pilot_runs(run_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (email, idempotency_key)
)
""".strip(),
    ),
)

MIGRATIONS: tuple[Migration, ...] = (
    MIGRATION_BASE_TABLES,
    MIGRATION_INDEXES,
    MIGRATION_IDEMPOTENCY,
)
SCHEMA_VERSION: int = max(migration.version for migration in MIGRATIONS)


@runtime_checkable
class PilotStoreProtocol(Protocol):
    """Structural contract of the pilot store; `PilotStore` implements it.

    `web_app` and any background task should depend on this protocol, not on the
    concrete class, so a test double or a different backend can be substituted.
    """

    retention_days: int

    @property
    def required_sql(self) -> tuple[str, ...]: ...

    async def start(self) -> None: ...

    async def close(self) -> None: ...

    async def ping(self) -> bool: ...

    async def apply_migrations(self) -> int: ...

    async def save_run(self, email: str, payload: dict[str, Any]) -> dict[str, Any]: ...

    async def reserve_idempotency(
        self, email: str, key: str, request_hash: str
    ) -> tuple[str, str | None]: ...

    async def bind_idempotency(self, email: str, key: str, run_id: str | uuid.UUID) -> None: ...

    async def release_idempotency(self, email: str, key: str) -> None: ...

    async def get_run(self, email: str, run_id: str | uuid.UUID) -> dict[str, Any] | None: ...

    async def list_runs(self, email: str, limit: int = 25) -> list[dict[str, Any]]: ...

    async def save_feedback(
        self, email: str, run_id: str | uuid.UUID, payload: dict[str, Any]
    ) -> str: ...

    async def list_feedback(self, email: str, limit: int = 50) -> list[dict[str, Any]]: ...

    async def delete_run(self, email: str, run_id: str | uuid.UUID) -> int: ...

    async def delete_user(self, email: str) -> int: ...

    async def purge_expired(self) -> int: ...

    async def run_maintenance_once(self) -> MaintenanceReport: ...


class PilotStore(PilotStoreProtocol):
    """Retention-aware, tenant-scoped run store for the Objection Copilot pilot."""

    def __init__(
        self,
        database_url: str | None = None,
        *,
        retention_days: int | None = None,
        clock: Callable[[], datetime] | None = None,
        force_memory: bool = False,
    ) -> None:
        # Demo mode passes force_memory so a process-local DATABASE_URL cannot
        # attach a pool. Empty database_url still falls through to the env var.
        if force_memory:
            self.database_url = None
        else:
            self.database_url = database_url or os.environ.get("DATABASE_URL")
        configured_retention = (
            int(os.environ.get("PILOT_RETENTION_DAYS", "30"))
            if retention_days is None
            else retention_days
        )
        self.retention_days = max(configured_retention, 1)
        self._clock: Callable[[], datetime] = clock or _utc_now
        self.pool: Any = None
        self.memory: dict[str, dict[str, dict[str, Any]]] = {}
        self.idempotency: dict[tuple[str, str], dict[str, Any]] = {}

    # -- introspection -------------------------------------------------

    @property
    def is_postgres(self) -> bool:
        """True once a Postgres pool is attached and SQL statements will be used."""
        return self.pool is not None

    @property
    def required_sql(self) -> tuple[str, ...]:
        """Every schema statement in order, including the migration table.

        For integrators that apply schema outside the application. Each statement
        is idempotent and the whole sequence matches what `apply_migrations()`
        would do, so a database built this way is immediately considered current.
        """
        statements = [MIGRATIONS_TABLE_SQL]
        for migration in MIGRATIONS:
            statements.extend(migration.statements)
        return tuple(statements)

    # -- lifecycle -----------------------------------------------------

    async def start(self) -> None:
        """Open the pool, migrate, and drop anything already out of retention.

        Idempotent, and a no-op in memory mode beyond the initial purge — the
        periodic maintenance task owns retention from then on.
        """
        if not self.database_url:
            await self.purge_expired()
            return
        if asyncpg is None:  # pragma: no cover - asyncpg is a declared dependency
            raise RuntimeError("DATABASE_URL requires asyncpg")
        if self.pool is not None:
            return
        self.pool = await asyncpg.create_pool(self.database_url, min_size=1, max_size=5)
        await self.apply_migrations()
        await self.purge_expired()

    async def close(self) -> None:
        """Close the pool if one is attached. Idempotent."""
        if self.pool is not None:
            await self.pool.close()
            self.pool = None

    async def ping(self) -> bool:
        """True when a trivial query succeeds. Memory mode needs no database."""
        if self.pool is None:
            return True
        return await self.pool.fetchval("SELECT 1") == 1

    async def apply_migrations(self) -> int:
        """Apply pending migrations and return how many were applied.

        Runs in one transaction under a Postgres advisory lock, so concurrent
        instances cannot race and a failed migration leaves no partial version.
        """
        if self.pool is None:
            return 0
        async with self.pool.acquire() as connection:
            async with connection.transaction():
                await connection.execute("SELECT pg_advisory_xact_lock($1)", MIGRATION_LOCK_KEY)
                await connection.execute(MIGRATIONS_TABLE_SQL)
                applied = {
                    row["version"]
                    for row in await connection.fetch(
                        "SELECT version FROM pilot_schema_migrations"
                    )
                }
                pending = [
                    migration for migration in MIGRATIONS if migration.version not in applied
                ]
                for migration in pending:
                    for statement in migration.statements:
                        await connection.execute(statement)
                    await connection.execute(
                        "INSERT INTO pilot_schema_migrations(version, name, applied_at) "
                        "VALUES($1, $2, $3) ON CONFLICT (version) DO NOTHING",
                        migration.version,
                        migration.name,
                        self._now(),
                    )
        return len(pending)

    # -- runs ----------------------------------------------------------

    async def save_run(self, email: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Upsert a run and return the stored payload, including `created_at`.

        The caller's dict is never mutated. Re-saving the same `run_id` for the
        same account replaces it; re-using it across accounts raises
        `PilotStoreConflictError` in both backends.
        """
        normalized_email = _normalize_email(email)
        if "run_id" not in payload:
            raise KeyError("run_id")
        run_id = _run_key(payload["run_id"])
        created_at = self._now()
        saved = copy.deepcopy(dict(payload))
        saved["run_id"] = run_id
        saved["created_at"] = _to_iso(created_at)
        if self.pool is not None:
            row = await self.pool.fetchrow(
                "INSERT INTO pilot_runs(run_id, email, created_at, payload) "
                "VALUES($1, $2, $3, $4::jsonb) "
                "ON CONFLICT (run_id) DO UPDATE "
                "SET created_at = EXCLUDED.created_at, payload = EXCLUDED.payload "
                "WHERE pilot_runs.email = EXCLUDED.email "
                "RETURNING run_id",
                _to_uuid(run_id, "run_id"),
                normalized_email,
                created_at,
                _jsonb_argument(saved),
            )
            if row is None:
                raise PilotStoreConflictError(
                    f"run {run_id} already belongs to a different account"
                )
        else:
            owner = self._owner_of(run_id)
            if owner is not None and owner != normalized_email:
                raise PilotStoreConflictError(
                    f"run {run_id} already belongs to a different account"
                )
            self.memory.setdefault(normalized_email, {})[run_id] = {
                "created_at": _to_iso(created_at),
                "payload": copy.deepcopy(saved),
            }
        return saved

    # -- idempotency ---------------------------------------------------

    async def reserve_idempotency(
        self, email: str, key: str, request_hash: str
    ) -> tuple[str, str | None]:
        """Claim an `Idempotency-Key` before any work is done.

        Returns `(state, run_id)` where `state` is one of:

        - `"new"`: this caller now owns the key and must call `bind_idempotency`.
        - `"replay"`: the key already completed; `run_id` is the original run.
        - `"conflict"`: the key was reused with a different request body.
        - `"pending"`: another request holds the key but has not finished yet.

        The claim is a database write, so a retry that lands on a different
        process or instance still sees the original request instead of minting a
        second run. In the memory backend the same contract holds within one
        process, which is the whole scope of a memory deployment.
        """
        normalized_email = _normalize_email(email)
        now = self._now()
        if self.pool is not None:
            async with self.pool.acquire() as connection:
                async with connection.transaction():
                    inserted = await connection.fetchval(
                        "INSERT INTO pilot_idempotency"
                        "(email, idempotency_key, request_hash, run_id, created_at) "
                        "VALUES($1, $2, $3, NULL, $4) "
                        "ON CONFLICT (email, idempotency_key) DO NOTHING "
                        "RETURNING idempotency_key",
                        normalized_email,
                        key,
                        request_hash,
                        now,
                    )
                    if inserted is not None:
                        return "new", None
                    row = await connection.fetchrow(
                        "SELECT request_hash, run_id FROM pilot_idempotency "
                        "WHERE email = $1 AND idempotency_key = $2 FOR UPDATE",
                        normalized_email,
                        key,
                    )
                    if row is None:  # pragma: no cover - only on concurrent deletion
                        return "new", None
                    if str(row["request_hash"]) != request_hash:
                        return "conflict", None
                    if row["run_id"] is not None:
                        return "replay", str(row["run_id"])
                    # The claim is older than any in-flight request could plausibly
                    # be, so the holder died between reserving and binding.
                    reclaimed = await connection.fetchval(
                        "UPDATE pilot_idempotency SET request_hash = $3, created_at = $4 "
                        "WHERE email = $1 AND idempotency_key = $2 AND run_id IS NULL "
                        "AND created_at <= $5 RETURNING idempotency_key",
                        normalized_email,
                        key,
                        request_hash,
                        now,
                        now - timedelta(seconds=IDEMPOTENCY_CLAIM_TTL_SECONDS),
                    )
                    if reclaimed is not None:
                        return "new", None
                    return "pending", None
        record = self.idempotency.get((normalized_email, key))
        if record is None:
            self.idempotency[(normalized_email, key)] = {
                "request_hash": request_hash,
                "run_id": None,
                "created_at": now,
            }
            return "new", None
        if str(record["request_hash"]) != request_hash:
            return "conflict", None
        if record["run_id"] is not None:
            return "replay", str(record["run_id"])
        if _as_utc(record["created_at"]) <= now - timedelta(
            seconds=IDEMPOTENCY_CLAIM_TTL_SECONDS
        ):
            record["request_hash"] = request_hash
            record["created_at"] = now
            return "new", None
        return "pending", None

    async def bind_idempotency(self, email: str, key: str, run_id: str | uuid.UUID) -> None:
        """Attach a reserved key to the run it produced.

        Raises `KeyError` if the caller does not hold an unbound claim, which
        keeps a handler from recording a replay against someone else's key.
        """
        normalized_email = _normalize_email(email)
        target = _to_uuid(_run_key(run_id), "run_id")
        if self.pool is not None:
            updated = await self.pool.fetchval(
                "UPDATE pilot_idempotency SET run_id = $3 "
                "WHERE email = $1 AND idempotency_key = $2 AND run_id IS NULL "
                "RETURNING idempotency_key",
                normalized_email,
                key,
                target,
            )
            if updated is None:
                raise KeyError(f"no unbound idempotency claim for {key!r}")
            return
        record = self.idempotency.get((normalized_email, key))
        if record is None or record["run_id"] is not None:
            raise KeyError(f"no unbound idempotency claim for {key!r}")
        record["run_id"] = str(target)

    async def release_idempotency(self, email: str, key: str) -> None:
        """Delete a claim that never produced a run.

        A bound claim is left alone, so a release racing with a successful
        request cannot erase a completed replay. Idempotent: releasing an
        unknown or already-released key is a no-op.
        """
        normalized_email = _normalize_email(email)
        if self.pool is not None:
            await self.pool.execute(
                "DELETE FROM pilot_idempotency "
                "WHERE email = $1 AND idempotency_key = $2 AND run_id IS NULL",
                normalized_email,
                key,
            )
            return
        record = self.idempotency.get((normalized_email, key))
        if record is not None and record["run_id"] is None:
            del self.idempotency[(normalized_email, key)]

    async def get_run(self, email: str, run_id: str | uuid.UUID) -> dict[str, Any] | None:
        """Return a run owned by `email`, or None if missing, foreign or expired."""
        normalized_email = _normalize_email(email)
        key = _run_key(run_id)
        cutoff = self._cutoff()
        if self.pool is not None:
            target = _try_uuid(key)
            if target is None:
                return None
            row = await self.pool.fetchrow(
                "SELECT run_id, created_at, payload FROM pilot_runs "
                "WHERE run_id = $1 AND email = $2 AND created_at >= $3",
                target,
                normalized_email,
                cutoff,
            )
            return None if row is None else _payload_from_row(row)
        record = self.memory.get(normalized_email, {}).get(key)
        if record is None or _parse_iso(record["created_at"]) < cutoff:
            return None
        return copy.deepcopy(record["payload"])

    async def list_runs(self, email: str, limit: int = 25) -> list[dict[str, Any]]:
        """Return `email`'s runs inside the retention window, newest first."""
        normalized_email = _normalize_email(email)
        bounded = _bounded_limit(limit)
        cutoff = self._cutoff()
        if self.pool is not None:
            rows = await self.pool.fetch(
                "SELECT run_id, created_at, payload FROM pilot_runs "
                "WHERE email = $1 AND created_at >= $2 "
                "ORDER BY created_at DESC LIMIT $3",
                normalized_email,
                cutoff,
                bounded,
            )
            return [_payload_from_row(row) for row in rows]
        records = [
            record
            for record in self.memory.get(normalized_email, {}).values()
            if _parse_iso(record["created_at"]) >= cutoff
        ]
        records.sort(
            key=lambda record: (_parse_iso(record["created_at"]), _run_key(record["payload"]["run_id"])),
            reverse=True,
        )
        return [copy.deepcopy(record["payload"]) for record in records[:bounded]]

    # -- feedback ------------------------------------------------------

    async def save_feedback(
        self, email: str, run_id: str | uuid.UUID, payload: dict[str, Any]
    ) -> str:
        """Attach feedback to a run and return the new `feedback_id` as a string.

        Raises `KeyError` when the parent run is missing, foreign or expired, so
        both backends fail the same way instead of relying on a Postgres foreign
        key violation.
        """
        normalized_email = _normalize_email(email)
        key = _run_key(run_id)
        cutoff = self._cutoff()
        feedback_id = str(uuid.uuid4())
        created_at = self._now()
        record: dict[str, Any] = {
            "feedback_id": feedback_id,
            "run_id": key,
            "created_at": _to_iso(created_at),
            "payload": copy.deepcopy(dict(payload)),
        }
        if self.pool is not None:
            target = _try_uuid(key)
            if target is None:
                raise KeyError(key)
            parent = await self.pool.fetchval(
                "SELECT 1 FROM pilot_runs WHERE run_id = $1 AND email = $2 AND created_at >= $3",
                target,
                normalized_email,
                cutoff,
            )
            if parent is None:
                raise KeyError(key)
            await self.pool.execute(
                "INSERT INTO pilot_feedback(feedback_id, run_id, email, created_at, payload) "
                "VALUES($1, $2, $3, $4, $5::jsonb)",
                _to_uuid(feedback_id, "feedback_id"),
                target,
                normalized_email,
                created_at,
                _jsonb_argument(record["payload"]),
            )
            return feedback_id
        run = self.memory.get(normalized_email, {}).get(key)
        if run is None or _parse_iso(run["created_at"]) < cutoff:
            raise KeyError(key)
        run.setdefault("feedback", []).append(copy.deepcopy(record))
        return feedback_id

    async def list_feedback(self, email: str, limit: int = 50) -> list[dict[str, Any]]:
        """Return `email`'s feedback, newest first, for runs still in retention."""
        normalized_email = _normalize_email(email)
        bounded = _bounded_limit(limit)
        cutoff = self._cutoff()
        if self.pool is not None:
            rows = await self.pool.fetch(
                "SELECT f.feedback_id, f.run_id, f.created_at, f.payload "
                "FROM pilot_feedback AS f "
                "JOIN pilot_runs AS r ON r.run_id = f.run_id "
                "WHERE r.email = $1 AND r.created_at >= $2 "
                "ORDER BY f.created_at DESC LIMIT $3",
                normalized_email,
                cutoff,
                bounded,
            )
            return [
                {
                    "feedback_id": str(row["feedback_id"]),
                    "run_id": str(row["run_id"]),
                    "created_at": _to_iso(row["created_at"]),
                    "payload": _as_payload(row["payload"]),
                }
                for row in rows
            ]
        records: list[dict[str, Any]] = []
        for run in self.memory.get(normalized_email, {}).values():
            if _parse_iso(run["created_at"]) < cutoff:
                continue
            for entry in run.get("feedback", []):
                records.append(copy.deepcopy(entry))
        records.sort(key=lambda entry: _parse_iso(entry["created_at"]), reverse=True)
        return records[:bounded]

    # -- deletion ------------------------------------------------------

    async def delete_run(self, email: str, run_id: str | uuid.UUID) -> int:
        """Delete one run and its feedback. Returns 1 if a run was removed, else 0."""
        normalized_email = _normalize_email(email)
        key = _run_key(run_id)
        if self.pool is not None:
            target = _try_uuid(key)
            if target is None:
                return 0
            rows = await self.pool.fetch(
                "DELETE FROM pilot_runs WHERE run_id = $1 AND email = $2 RETURNING run_id",
                target,
                normalized_email,
            )
            return len(rows)
        records = self.memory.get(normalized_email, {})
        if key not in records:
            return 0
        del records[key]
        if not records:
            del self.memory[normalized_email]
        return 1

    async def delete_user(self, email: str) -> int:
        """Delete every run and feedback row for `email`; return the runs removed."""
        normalized_email = _normalize_email(email)
        if self.pool is not None:
            async with self.pool.acquire() as connection:
                async with connection.transaction():
                    rows = await connection.fetch(
                        "DELETE FROM pilot_runs WHERE email = $1 RETURNING run_id",
                        normalized_email,
                    )
                    # ON DELETE CASCADE covers the runs; this also clears any row
                    # whose parent run is already gone.
                    await connection.execute(
                        "DELETE FROM pilot_feedback WHERE email = $1", normalized_email
                    )
                    # An unbound claim has no run to cascade from, so erase those
                    # explicitly or a deleted user could keep replaying a key.
                    await connection.execute(
                        "DELETE FROM pilot_idempotency WHERE email = $1", normalized_email
                    )
            return len(rows)
        removed = self.memory.pop(normalized_email, {})
        for (owner_email, key) in [
            pair for pair in self.idempotency if pair[0] == normalized_email
        ]:
            del self.idempotency[(owner_email, key)]
        return len(removed)

    async def purge_expired(self) -> int:
        """Delete runs older than the retention window; return how many were removed."""
        cutoff = self._cutoff()
        if self.pool is not None:
            rows = await self.pool.fetch(
                "DELETE FROM pilot_runs WHERE created_at < $1 RETURNING run_id", cutoff
            )
            # Claims that never bound to a run, and claims whose run was written
            # before retention started, must not outlive the data they describe.
            await self.pool.execute(
                "DELETE FROM pilot_idempotency WHERE created_at < $1", cutoff
            )
            return len(rows)
        purged = 0
        for normalized_email, records in list(self.memory.items()):
            for key in [
                key
                for key, record in records.items()
                if _parse_iso(record["created_at"]) < cutoff
            ]:
                del records[key]
                purged += 1
            if not records:
                del self.memory[normalized_email]
        for pair in [
            pair
            for pair, record in self.idempotency.items()
            if _as_utc(record["created_at"]) < cutoff
        ]:
            del self.idempotency[pair]
        return purged

    # -- maintenance ---------------------------------------------------

    async def run_maintenance_once(self) -> MaintenanceReport:
        """Run one maintenance pass. Idempotent, cheap, and safe to call in a loop.

        Scheduling belongs to the caller: run it from a background task, a cron
        job or an admin route. See the module docstring for an example.
        """
        purged = await self.purge_expired()
        return MaintenanceReport(purged_runs=purged, retention_days=self.retention_days)

    # -- internals -----------------------------------------------------

    def _now(self) -> datetime:
        return _as_utc(self._clock())

    def _cutoff(self) -> datetime:
        return self._now() - timedelta(days=self.retention_days)

    def _owner_of(self, run_id: str) -> str | None:
        for normalized_email, records in self.memory.items():
            if run_id in records:
                return normalized_email
        return None


# -- module helpers ------------------------------------------------------


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _to_iso(value: datetime) -> str:
    """Single ISO-8601 UTC representation used by every backend and by the API."""
    return _as_utc(value).isoformat()


def _parse_iso(value: str) -> datetime:
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = f"{text[:-1]}+00:00"
    return _as_utc(datetime.fromisoformat(text))


def _normalize_email(email: str) -> str:
    return str(email).strip().casefold()


def _run_key(run_id: str | uuid.UUID) -> str:
    return str(run_id).strip()


def _try_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(value)
    except (AttributeError, ValueError):
        return None


def _to_uuid(value: str, field: str) -> uuid.UUID:
    parsed = _try_uuid(value)
    if parsed is None:
        raise ValueError(f"{field} must be a UUID, got {value!r}")
    return parsed


def _bounded_limit(limit: int) -> int:
    return max(1, min(int(limit), MAX_LIST_LIMIT))


def _as_payload(raw: Any) -> dict[str, Any]:
    """Normalise a JSONB column, which asyncpg may hand back as str or dict.

    Databases written by the previous implementation bound `json.dumps(payload)`
    into a `::jsonb` parameter, which asyncpg encodes a second time, so those
    rows hold a JSON *string* rather than a JSON object. Both shapes decode to
    the same dict here, so an upgraded database keeps serving old rows.
    """
    if isinstance(raw, dict):
        return dict(raw)
    decoded = json.loads(raw)
    if not isinstance(decoded, dict):
        raise ValueError("stored payload is not a JSON object")
    return decoded


def _jsonb_argument(payload: dict[str, Any]) -> str:
    """Value bound to a jsonb column parameter.

    A JSON **string**, because that is what asyncpg's jsonb codec accepts.
    Measured against PostgreSQL 16 with the pinned asyncpg:

    * ``dict`` bound to ``$1``       -> ``DataError: expected str, got dict``
    * ``dict`` bound to ``$1::jsonb`` -> ``DataError: expected str, got dict``

    The cast makes no difference; the codec rejects the mapping either way. The
    explicit ``::jsonb`` is kept because it states the intended column type at
    the call site, and because with a string argument Postgres parses the text
    into a real JSON document, so the column stays queryable
    (``payload->>'run_id'``). Rows written by any earlier revision are read back
    by ``_as_payload``, which accepts a decoded object or a JSON string.
    """
    return json.dumps(payload, ensure_ascii=True, sort_keys=True, default=str)


def _payload_from_row(row: Any) -> dict[str, Any]:
    payload = _as_payload(row["payload"])
    payload["run_id"] = str(row["run_id"])
    payload["created_at"] = _to_iso(row["created_at"])
    return payload
