"""Tests for the pilot persistence layer.

Three suites live here, in increasing order of realism:

* `TestPilotStoreMemory` -- always runs. The memory backend and the shared
  contract: created_at, retention, tenant isolation, delete counts, maintenance.
* `TestPilotStoreSchema` / `TestPilotStoreSql` -- always run, no database. The
  migration list, the required SQL, and the exact statements/parameters that would
  be sent to Postgres (via a recording pool in place of asyncpg).
* `TestPilotStorePostgres` -- runs only when `TEST_DATABASE_URL` is set, against a
  real database, and skips cleanly (no connection attempted) when it is unset.
  CI-ready: point `TEST_DATABASE_URL` at a throwaway Postgres -- e.g. a
  `services.postgres` container -- and the whole class runs.

The Postgres suite truncates the pilot tables between tests. Point
`TEST_DATABASE_URL` at a database whose `public` schema you are happy to have the
`pilot_*` tables in.
"""
from __future__ import annotations

import json
import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from orchestrator.pilot_store import (
    IDEMPOTENCY_CLAIM_TTL_SECONDS,
    MIGRATIONS,
    SCHEMA_VERSION,
    MaintenanceReport,
    PilotStore,
    PilotStoreConflictError,
    PilotStoreProtocol,
)

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()

PILOT_TABLES = ("pilot_feedback", "pilot_runs", "pilot_schema_migrations")

# 2026-03-01T12:00:00Z minus the default 30 day retention window.
CUTOFF_30D = datetime(2026, 1, 30, 12, 0, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


class FakeClock:
    """Injected clock, so retention is testable without sleeping."""

    def __init__(self, start: datetime):
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now = self.now + timedelta(**kwargs)


def fixed_clock() -> FakeClock:
    return FakeClock(datetime(2026, 3, 1, 12, 0, 0, tzinfo=timezone.utc))


def make_payload(run_id: str | None = None, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "run_id": run_id or str(uuid.uuid4()),
        "status": "answered",
        "classification": {"objection_id": "2.1", "risk": "high"},
        "answer": "Document the classification rationale.",
    }
    payload.update(overrides)
    return payload


def memory_store(*, retention_days: int = 30) -> tuple[PilotStore, FakeClock]:
    clock = fixed_clock()
    return (
        PilotStore(database_url="", retention_days=retention_days, clock=clock),
        clock,
    )


def is_uuid(value: Any) -> bool:
    return isinstance(value, uuid.UUID)


class RecordingPool:
    """asyncpg-shaped pool that records calls instead of executing SQL."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.rows: list[Any] = []
        self.row: Any = None
        self.value: Any = 1

    @property
    def queries(self) -> list[str]:
        return [query for query, _ in self.calls]

    def ran(self, fragment: str) -> bool:
        """True when a recorded query contains `fragment`."""
        return any(fragment in query for query in self.queries)

    def only(self, fragment: str) -> str:
        matches = [query for query in self.queries if fragment in query]
        assert len(matches) == 1, f"expected exactly one {fragment!r} query, got {matches}"
        return matches[0]

    def params(self, fragment: str) -> list[tuple[Any, ...]]:
        return [args for query, args in self.calls if fragment in query]

    def bound_params(self, fragment: str) -> list[Any]:
        return [arg for args in self.params(fragment) for arg in args]

    def _record(self, query: str, *args: Any) -> None:
        self.calls.append((" ".join(query.split()), args))

    async def execute(self, query: str, *args: Any) -> str:
        self._record(query, *args)
        return "INSERT 0 1"

    async def fetchrow(self, query: str, *args: Any) -> Any:
        self._record(query, *args)
        return self.row

    async def fetchval(self, query: str, *args: Any) -> Any:
        self._record(query, *args)
        return self.value

    async def fetch(self, query: str, *args: Any) -> list[Any]:
        self._record(query, *args)
        return list(self.rows)

    async def close(self) -> None:
        return None

    def acquire(self) -> RecordingPool:
        return self

    def transaction(self) -> RecordingPool:
        return self

    async def __aenter__(self) -> RecordingPool:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None


class ExplodingPool(RecordingPool):
    """Fails every query, to prove the store does not swallow database errors."""

    async def execute(self, query: str, *args: Any) -> str:
        raise RuntimeError("database is unavailable")

    async def fetchrow(self, query: str, *args: Any) -> Any:
        raise RuntimeError("database is unavailable")

    async def fetchval(self, query: str, *args: Any) -> Any:
        raise RuntimeError("database is unavailable")

    async def fetch(self, query: str, *args: Any) -> list[Any]:
        raise RuntimeError("database is unavailable")


def sql_store(pool: RecordingPool) -> PilotStore:
    """A store with a pool attached, without touching the network."""
    store = PilotStore(database_url="", retention_days=30, clock=fixed_clock())
    store.pool = pool
    return store


@asynccontextmanager
async def _pg_store(
    retention_days: int = 30,
) -> AsyncIterator[tuple[PilotStore, FakeClock]]:
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set; skipping the Postgres suite")
    clock = fixed_clock()
    store = PilotStore(
        database_url=TEST_DATABASE_URL, retention_days=retention_days, clock=clock
    )
    await store.start()
    await _truncate(store)
    try:
        yield store, clock
    finally:
        await _truncate(store)
        await store.close()


async def _truncate(store: PilotStore) -> None:
    if store.pool is None:
        return
    await store.pool.execute("TRUNCATE pilot_feedback, pilot_runs CASCADE")


@pytest.fixture
async def pg_store() -> AsyncIterator[PilotStore]:
    async with _pg_store() as (store, _clock):
        yield store


# ---------------------------------------------------------------------------
# memory backend
# ---------------------------------------------------------------------------


class TestPilotStoreMemory:
    async def test_start_close_ping_without_a_database(self) -> None:
        store, _ = memory_store()
        assert store.is_postgres is False
        await store.start()
        assert store.pool is None
        assert await store.ping() is True
        await store.close()
        await store.close()

    async def test_save_run_returns_payload_with_created_at(self) -> None:
        store, clock = memory_store()
        payload = make_payload()
        saved = await store.save_run("ae@example.com", payload)

        assert "created_at" not in payload, "the caller's dict must not be mutated"
        assert saved["created_at"] == "2026-03-01T12:00:00+00:00"
        assert saved["run_id"] == payload["run_id"]
        assert saved["classification"] == payload["classification"]

        clock.advance(seconds=1)
        assert await store.get_run("ae@example.com", payload["run_id"]) == saved

    async def test_saved_payload_is_the_exact_object_the_reads_return(self) -> None:
        store, _ = memory_store()
        saved = await store.save_run("ae@example.com", make_payload())
        listed = await store.list_runs("ae@example.com")

        assert listed == [saved]
        assert await store.get_run("ae@example.com", saved["run_id"]) == saved
        assert listed[0]["created_at"] == saved["created_at"]

    async def test_stored_payload_is_decoupled_from_the_caller(self) -> None:
        store, _ = memory_store()
        payload = make_payload()
        saved = await store.save_run("ae@example.com", payload)
        payload["answer"] = "mutated after save"
        saved["answer"] = "mutated after return"

        stored = await store.get_run("ae@example.com", saved["run_id"])
        assert stored is not None
        assert stored["answer"] == "Document the classification rationale."

    async def test_save_run_requires_a_run_id(self) -> None:
        store, _ = memory_store()
        with pytest.raises(KeyError):
            await store.save_run("ae@example.com", {"status": "answered"})

    async def test_save_run_accepts_uuid_objects(self) -> None:
        store, _ = memory_store()
        run_id = uuid.uuid4()
        saved = await store.save_run("ae@example.com", make_payload(run_id=str(run_id)))

        assert saved["run_id"] == str(run_id)
        assert await store.get_run("ae@example.com", run_id) == saved

    async def test_get_run_is_retention_aware(self) -> None:
        store, clock = memory_store(retention_days=7)
        saved = await store.save_run("ae@example.com", make_payload())

        clock.advance(days=6, hours=23)
        assert await store.get_run("ae@example.com", saved["run_id"]) == saved

        clock.advance(hours=2)
        assert await store.get_run("ae@example.com", saved["run_id"]) is None

    async def test_list_runs_is_retention_aware_and_newest_first(self) -> None:
        store, clock = memory_store(retention_days=7)
        old = await store.save_run("ae@example.com", make_payload())
        clock.advance(days=5)
        middle = await store.save_run("ae@example.com", make_payload())
        clock.advance(days=5)
        new = await store.save_run("ae@example.com", make_payload())

        listed = await store.list_runs("ae@example.com")
        assert [item["run_id"] for item in listed] == [new["run_id"], middle["run_id"]]
        assert old["run_id"] not in {item["run_id"] for item in listed}

    async def test_list_runs_clamps_the_limit(self) -> None:
        store, _ = memory_store()
        for _ in range(3):
            await store.save_run("ae@example.com", make_payload())
        assert len(await store.list_runs("ae@example.com", 0)) == 1
        assert len(await store.list_runs("ae@example.com", 10**6)) == 3

    async def test_get_run_treats_an_unparseable_run_id_as_missing(self) -> None:
        store, _ = memory_store()
        assert await store.get_run("ae@example.com", "not-a-run") is None

    async def test_feedback_round_trip(self) -> None:
        store, _ = memory_store()
        saved = await store.save_run("ae@example.com", make_payload())
        feedback_id = await store.save_feedback(
            "ae@example.com", saved["run_id"], {"rating": 4, "helpful": True}
        )

        assert isinstance(feedback_id, str)
        assert uuid.UUID(feedback_id)

        items = await store.list_feedback("ae@example.com")
        assert len(items) == 1
        assert items[0]["feedback_id"] == feedback_id
        assert items[0]["run_id"] == saved["run_id"]
        assert items[0]["payload"] == {"rating": 4, "helpful": True}
        assert items[0]["created_at"] == "2026-03-01T12:00:00+00:00"

    async def test_feedback_requires_a_live_parent_run(self) -> None:
        store, _ = memory_store()
        with pytest.raises(KeyError):
            await store.save_feedback("ae@example.com", str(uuid.uuid4()), {"rating": 1})

    async def test_feedback_hides_expired_runs(self) -> None:
        store, clock = memory_store(retention_days=2)
        saved = await store.save_run("ae@example.com", make_payload())
        await store.save_feedback("ae@example.com", saved["run_id"], {"rating": 5})

        clock.advance(days=3)
        assert await store.list_feedback("ae@example.com") == []
        with pytest.raises(KeyError):
            await store.save_feedback("ae@example.com", saved["run_id"], {"rating": 1})

    async def test_delete_run_returns_accurate_counts(self) -> None:
        store, _ = memory_store()
        saved = await store.save_run("ae@example.com", make_payload())

        assert await store.delete_run("ae@example.com", saved["run_id"]) == 1
        assert await store.delete_run("ae@example.com", saved["run_id"]) == 0
        assert await store.get_run("ae@example.com", saved["run_id"]) is None

    async def test_delete_run_reports_zero_for_another_tenant(self) -> None:
        store, _ = memory_store()
        saved = await store.save_run("ae@example.com", make_payload())
        assert await store.delete_run("other@example.com", saved["run_id"]) == 0
        assert await store.get_run("ae@example.com", saved["run_id"]) == saved

    async def test_delete_run_cascades_to_feedback(self) -> None:
        store, _ = memory_store()
        saved = await store.save_run("ae@example.com", make_payload())
        await store.save_feedback("ae@example.com", saved["run_id"], {"rating": 3})

        assert await store.delete_run("ae@example.com", saved["run_id"]) == 1
        assert await store.list_feedback("ae@example.com") == []

    async def test_delete_user_counts_runs_and_spares_other_tenants(self) -> None:
        store, _ = memory_store()
        for _ in range(3):
            await store.save_run("ae@example.com", make_payload())
        first = (await store.list_runs("ae@example.com"))[0]
        await store.save_feedback("ae@example.com", first["run_id"], {"rating": 4})
        keeper = await store.save_run("other@example.com", make_payload())

        assert await store.delete_user("ae@example.com") == 3
        assert await store.delete_user("ae@example.com") == 0
        assert await store.list_runs("ae@example.com") == []
        assert await store.list_feedback("ae@example.com") == []
        assert await store.get_run("other@example.com", keeper["run_id"]) == keeper

    async def test_purge_expired_removes_only_expired_runs(self) -> None:
        store, clock = memory_store(retention_days=5)
        expired = await store.save_run("ae@example.com", make_payload())
        clock.advance(days=6)
        fresh = await store.save_run("ae@example.com", make_payload())

        assert await store.purge_expired() == 1
        assert await store.purge_expired() == 0
        assert await store.get_run("ae@example.com", expired["run_id"]) is None
        assert await store.get_run("ae@example.com", fresh["run_id"]) == fresh

    async def test_purge_expired_cascades_to_feedback(self) -> None:
        store, clock = memory_store(retention_days=1)
        saved = await store.save_run("ae@example.com", make_payload())
        await store.save_feedback("ae@example.com", saved["run_id"], {"rating": 2})

        clock.advance(days=2)
        assert await store.purge_expired() == 1
        assert await store.list_feedback("ae@example.com") == []

    async def test_purge_expired_drops_empty_tenants(self) -> None:
        store, clock = memory_store(retention_days=1)
        await store.save_run("ae@example.com", make_payload())
        clock.advance(days=2)
        await store.purge_expired()
        assert "ae@example.com" not in store.memory

    async def test_idempotency_claim_replay_conflict_and_release(self) -> None:
        store, _ = memory_store()
        run_id = str(uuid.uuid4())
        assert await store.reserve_idempotency("ae@example.com", "k", "hash") == ("new", None)
        assert await store.reserve_idempotency("ae@example.com", "k", "hash") == ("pending", None)
        assert await store.reserve_idempotency("ae@example.com", "k", "other") == (
            "conflict",
            None,
        )
        # Another tenant has its own namespace for the same key string.
        assert await store.reserve_idempotency("two@example.com", "k", "hash") == ("new", None)

        await store.save_run("ae@example.com", make_payload(run_id))
        await store.bind_idempotency("ae@example.com", "k", run_id)
        assert await store.reserve_idempotency("ae@example.com", "k", "hash") == ("replay", run_id)

        # Releasing a bound claim must not erase a completed replay.
        await store.release_idempotency("ae@example.com", "k")
        assert await store.reserve_idempotency("ae@example.com", "k", "hash") == ("replay", run_id)
        with pytest.raises(KeyError):
            await store.bind_idempotency("ae@example.com", "k", run_id)

    async def test_an_abandoned_claim_is_reclaimed_after_the_ttl(self) -> None:
        store, clock = memory_store()
        assert await store.reserve_idempotency("ae@example.com", "k", "hash") == ("new", None)
        clock.advance(seconds=IDEMPOTENCY_CLAIM_TTL_SECONDS + 1)
        # A crashed request leaves the key stuck; a later retry must take it over.
        assert await store.reserve_idempotency("ae@example.com", "k", "hash") == ("new", None)

    async def test_claims_are_cleared_with_their_data(self) -> None:
        store, clock = memory_store(retention_days=1)
        await store.save_run("ae@example.com", make_payload())
        await store.reserve_idempotency("ae@example.com", "bound", "hash")
        await store.reserve_idempotency("ae@example.com", "unbound", "hash")

        await store.delete_user("ae@example.com")
        assert store.idempotency == {}

        await store.save_run("two@example.com", make_payload())
        await store.reserve_idempotency("two@example.com", "k", "hash")
        clock.advance(days=2)
        await store.purge_expired()
        assert store.idempotency == {}

    async def test_run_maintenance_once_reports_and_is_idempotent(self) -> None:
        store, clock = memory_store(retention_days=3)
        await store.save_run("ae@example.com", make_payload())
        clock.advance(days=4)
        await store.save_run("ae@example.com", make_payload())

        assert await store.run_maintenance_once() == MaintenanceReport(
            purged_runs=1, retention_days=3
        )
        assert await store.run_maintenance_once() == MaintenanceReport(0, 3)

    async def test_tenant_isolation_across_every_read(self) -> None:
        store, _ = memory_store()
        mine = await store.save_run("AE-One@Example.com", make_payload())
        theirs = await store.save_run("ae-two@example.com", make_payload())

        assert await store.get_run("ae-two@example.com", mine["run_id"]) is None
        assert await store.get_run("ae-one@example.com", theirs["run_id"]) is None
        listed = await store.list_runs("ae-one@example.com")
        assert [item["run_id"] for item in listed] == [mine["run_id"]]
        assert await store.list_feedback("ae-one@example.com") == []
        assert await store.list_feedback("ae-two@example.com") == []

    async def test_emails_are_matched_case_insensitively(self) -> None:
        store, _ = memory_store()
        saved = await store.save_run("AE@Example.COM", make_payload())
        assert await store.get_run("ae@example.com", saved["run_id"]) == saved
        assert len(await store.list_runs("  AE@example.com  ")) == 1

    async def test_upsert_replaces_a_run_for_the_same_account(self) -> None:
        store, clock = memory_store()
        run_id = str(uuid.uuid4())
        first = await store.save_run("ae@example.com", make_payload(run_id))
        clock.advance(hours=1)
        second = await store.save_run(
            "ae@example.com", make_payload(run_id, answer="Revised answer.")
        )

        assert second["created_at"] != first["created_at"]
        assert await store.get_run("ae@example.com", run_id) == second
        assert len(await store.list_runs("ae@example.com")) == 1

    async def test_upsert_refuses_to_steal_another_tenants_run(self) -> None:
        store, _ = memory_store()
        run_id = str(uuid.uuid4())
        await store.save_run("ae@example.com", make_payload(run_id))

        with pytest.raises(PilotStoreConflictError):
            await store.save_run("ae-two@example.com", make_payload(run_id))
        assert await store.list_runs("ae-two@example.com") == []

    async def test_pilot_store_satisfies_the_protocol(self) -> None:
        store, _ = memory_store()
        assert isinstance(store, PilotStoreProtocol)
        for name in (
            "start",
            "close",
            "ping",
            "apply_migrations",
            "save_run",
            "get_run",
            "list_runs",
            "save_feedback",
            "list_feedback",
            "delete_run",
            "delete_user",
            "purge_expired",
            "run_maintenance_once",
        ):
            assert callable(getattr(store, name))


# ---------------------------------------------------------------------------
# schema and SQL shape -- no database needed
# ---------------------------------------------------------------------------


class TestPilotStoreSchema:
    def test_schema_version_matches_the_migration_list(self) -> None:
        assert SCHEMA_VERSION == max(migration.version for migration in MIGRATIONS)
        versions = [migration.version for migration in MIGRATIONS]
        assert versions == sorted(versions)
        assert len(set(versions)) == len(versions)

    def test_required_sql_is_ordered_and_idempotent(self) -> None:
        required = PilotStore(database_url="").required_sql
        assert required[0].startswith("CREATE TABLE IF NOT EXISTS pilot_schema_migrations")
        assert len(required) == 1 + sum(len(m.statements) for m in MIGRATIONS)
        assert all("IF NOT EXISTS" in statement for statement in required)
        for table in ("pilot_runs", "pilot_feedback"):
            assert any(f"CREATE TABLE IF NOT EXISTS {table}" in s for s in required)

    def test_migrations_declare_the_required_indexes(self) -> None:
        required = " ".join(PilotStore(database_url="").required_sql)
        assert "pilot_runs_email_created_at_idx" in required
        assert "ON pilot_runs (email, created_at DESC)" in required
        assert "pilot_feedback_run_id_idx" in required
        assert "ON pilot_feedback (run_id)" in required

    def test_feedback_table_cascades(self) -> None:
        required = " ".join(PilotStore(database_url="").required_sql)
        assert "REFERENCES pilot_runs(run_id) ON DELETE CASCADE" in required

    async def test_apply_migrations_is_a_no_op_in_memory_mode(self) -> None:
        store, _ = memory_store()
        assert await store.apply_migrations() == 0


class TestPilotStoreSql:
    async def test_save_run_binds_a_uuid_a_utc_timestamp_and_jsonb(self) -> None:
        pool = RecordingPool()
        run_id = uuid.uuid4()
        pool.row = {"run_id": run_id}
        store = sql_store(pool)

        saved = await store.save_run("ae@example.com", make_payload(str(run_id)))

        insert = pool.params("INSERT INTO pilot_runs")[0]
        assert is_uuid(insert[0]), "run_id must be bound as uuid.UUID, not str"
        assert insert[1] == "ae@example.com"
        assert isinstance(insert[2], datetime)
        assert insert[2].tzinfo is not None
        assert insert[2].utcoffset() == timedelta(0)
        # A mapping, not a pre-serialised str: asyncpg json-dumps whatever it is
        # handed for a jsonb parameter, so a str would store a JSON string.
        assert insert[3] == saved
        assert isinstance(insert[3], dict)
        # The parameter must NOT carry an explicit `::jsonb` cast. A cast makes
        # asyncpg infer the parameter as text, and its text codec rejects a dict:
        # `invalid input for query argument $4: {...} (expected str, got dict)`.
        # That only surfaces against a real PostgreSQL, which is why the CI
        # postgres job exists rather than a mock.
        statement = pool.only("INSERT INTO pilot_runs")
        assert "::jsonb" not in statement, "an explicit cast breaks the jsonb codec"
        assert "VALUES($1, $2, $3, $4)" in statement
        assert "ON CONFLICT (run_id) DO UPDATE" in statement

    async def test_get_run_binds_a_uuid_and_the_retention_cutoff(self) -> None:
        pool = RecordingPool()
        store = sql_store(pool)
        assert await store.get_run("ae@example.com", str(uuid.uuid4())) is None

        args = pool.params("AND created_at >= $3")[0]
        assert is_uuid(args[0])
        assert args[1] == "ae@example.com"
        assert args[2] == CUTOFF_30D

    async def test_list_runs_binds_the_cutoff_and_a_limit(self) -> None:
        pool = RecordingPool()
        store = sql_store(pool)
        await store.list_runs("ae@example.com", 5000)

        args = pool.params("ORDER BY created_at DESC LIMIT $3")[0]
        assert list(args) == ["ae@example.com", CUTOFF_30D, 200]

    async def test_save_feedback_binds_uuids(self) -> None:
        pool = RecordingPool()
        store = sql_store(pool)
        feedback_id = await store.save_feedback(
            "ae@example.com", str(uuid.uuid4()), {"rating": 5}
        )

        assert is_uuid(pool.params("SELECT 1 FROM pilot_runs")[0][0])
        insert = pool.params("INSERT INTO pilot_feedback")[0]
        assert all(is_uuid(value) for value in insert[:2]), "feedback_id then run_id"
        assert str(insert[0]) == feedback_id
        assert insert[2] == "ae@example.com"
        assert insert[4] == {"rating": 5}
        assert isinstance(insert[4], dict)

    async def test_an_unparseable_run_id_never_reaches_postgres(self) -> None:
        pool = RecordingPool()
        store = sql_store(pool)

        assert await store.get_run("ae@example.com", "not-a-uuid") is None
        assert await store.delete_run("ae@example.com", "not-a-uuid") == 0
        with pytest.raises(KeyError):
            await store.save_feedback("ae@example.com", "not-a-uuid", {"rating": 1})
        assert pool.calls == [], "a bad run_id must not be sent to the database"

    async def test_delete_statements_return_rows_for_accurate_counts(self) -> None:
        pool = RecordingPool()
        pool.rows = [{"run_id": uuid.uuid4()}]
        store = sql_store(pool)

        assert await store.delete_run("ae@example.com", str(uuid.uuid4())) == 1
        assert await store.delete_user("ae@example.com") == 1
        assert await store.purge_expired() == 1

        assert pool.ran("DELETE FROM pilot_runs WHERE run_id = $1 AND email = $2")
        assert pool.ran("DELETE FROM pilot_runs WHERE email = $1 RETURNING run_id")
        assert pool.ran("DELETE FROM pilot_runs WHERE created_at < $1 RETURNING run_id")
        assert pool.ran("DELETE FROM pilot_feedback WHERE email = $1")
        assert "RETURNING run_id" in pool.only("DELETE FROM pilot_runs WHERE created_at")

    async def test_list_feedback_joins_the_run_for_tenant_and_retention(self) -> None:
        pool = RecordingPool()
        store = sql_store(pool)
        await store.list_feedback("ae@example.com")

        query = pool.only("FROM pilot_feedback AS f")
        assert "JOIN pilot_runs AS r ON r.run_id = f.run_id" in query
        assert "WHERE r.email = $1 AND r.created_at >= $2" in query

    async def test_created_at_on_read_comes_from_the_timestamp_column(self) -> None:
        pool = RecordingPool()
        run_id = uuid.uuid4()
        created_at = datetime(2026, 3, 1, 12, 0, 0, 123456, tzinfo=timezone.utc)
        pool.row = {
            "run_id": run_id,
            "created_at": created_at,
            "payload": {"run_id": str(run_id), "created_at": "1999-01-01T00:00:00+00:00"},
        }
        store = sql_store(pool)

        assert await store.get_run("ae@example.com", str(run_id)) == {
            "run_id": str(run_id),
            "created_at": "2026-03-01T12:00:00.123456+00:00",
        }

    async def test_a_legacy_double_encoded_payload_row_still_decodes(self) -> None:
        pool = RecordingPool()
        run_id = uuid.uuid4()
        pool.row = {
            "run_id": run_id,
            "created_at": datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc),
            # What the previous implementation stored: JSON text inside JSONB.
            "payload": json.dumps({"run_id": str(run_id), "answer": "Legacy row."}),
        }
        store = sql_store(pool)

        assert await store.get_run("ae@example.com", str(run_id)) == {
            "run_id": str(run_id),
            "answer": "Legacy row.",
            "created_at": "2026-03-01T12:00:00+00:00",
        }

    async def test_list_runs_maps_rows_to_the_same_shape_as_save_run(self) -> None:
        pool = RecordingPool()
        run_id = uuid.uuid4()
        pool.rows = [
            {
                "run_id": run_id,
                "created_at": datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc),
                "payload": {"run_id": str(run_id), "answer": "A"},
            }
        ]
        store = sql_store(pool)

        assert await store.list_runs("ae@example.com") == [
            {"run_id": str(run_id), "answer": "A", "created_at": "2026-03-01T12:00:00+00:00"}
        ]

    async def test_migrations_take_an_advisory_lock_and_record_versions(self) -> None:
        pool = RecordingPool()
        store = sql_store(pool)

        assert await store.apply_migrations() == len(MIGRATIONS)
        assert pool.ran("pg_advisory_xact_lock")
        assert pool.ran("SELECT version FROM pilot_schema_migrations")
        recorded = pool.bound_params("INSERT INTO pilot_schema_migrations")
        assert recorded[0::3] == [m.version for m in MIGRATIONS]
        assert recorded[1::3] == [m.name for m in MIGRATIONS]
        assert pool.ran("ON CONFLICT (version) DO NOTHING")

    async def test_already_migrated_database_applies_nothing(self) -> None:
        pool = RecordingPool()
        pool.rows = [{"version": m.version} for m in MIGRATIONS]
        store = sql_store(pool)

        assert await store.apply_migrations() == 0
        assert pool.params("INSERT INTO pilot_schema_migrations") == []

    async def test_database_errors_are_never_swallowed(self) -> None:
        store = sql_store(ExplodingPool())

        with pytest.raises(RuntimeError, match="database is unavailable"):
            await store.save_run("ae@example.com", make_payload())
        with pytest.raises(RuntimeError, match="database is unavailable"):
            await store.get_run("ae@example.com", str(uuid.uuid4()))
        with pytest.raises(RuntimeError, match="database is unavailable"):
            await store.list_runs("ae@example.com")
        with pytest.raises(RuntimeError, match="database is unavailable"):
            await store.purge_expired()
        with pytest.raises(RuntimeError, match="database is unavailable"):
            await store.delete_user("ae@example.com")
        with pytest.raises(RuntimeError, match="database is unavailable"):
            await store.apply_migrations()


# ---------------------------------------------------------------------------
# postgres backend -- only when TEST_DATABASE_URL is set
# ---------------------------------------------------------------------------


class TestPilotStorePostgres:
    async def test_start_migrates_and_is_idempotent(self, pg_store: PilotStore) -> None:
        assert await pg_store.apply_migrations() == 0
        assert await pg_store.ping() is True
        await pg_store.start()

        async with pg_store.pool.acquire() as connection:
            version = await connection.fetchval(
                "SELECT max(version) FROM pilot_schema_migrations"
            )
        assert version == SCHEMA_VERSION

    async def test_expected_tables_indexes_and_cascade_exist(
        self, pg_store: PilotStore
    ) -> None:
        async with pg_store.pool.acquire() as connection:
            tables = {
                row["table_name"]
                for row in await connection.fetch(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public'"
                )
            }
            indexes = {
                row["indexname"]
                for row in await connection.fetch(
                    "SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"
                )
            }
            delete_rule = await connection.fetchval(
                "SELECT confdeltype FROM pg_constraint "
                "WHERE conname = 'pilot_feedback_run_id_fkey'"
            )
            # asyncpg hands back a `char` column as bytes, so decode before
            # comparing. This assertion only ever ran against a real database,
            # which is why it is in the CI postgres job.
            if isinstance(delete_rule, bytes):
                delete_rule = delete_rule.decode("ascii")

        assert {"pilot_runs", "pilot_feedback", "pilot_idempotency", "pilot_schema_migrations"} <= tables
        assert "pilot_runs_email_created_at_idx" in indexes
        assert "pilot_feedback_run_id_idx" in indexes
        assert delete_rule == "c", "feedback must cascade when a run is deleted"

    async def test_the_run_id_column_is_a_uuid_column(
        self, pg_store: PilotStore
    ) -> None:
        run_id = uuid.uuid4()
        saved = await pg_store.save_run("ae@example.com", make_payload(str(run_id)))

        async with pg_store.pool.acquire() as connection:
            stored = await connection.fetchval(
                "SELECT run_id FROM pilot_runs WHERE email = $1", "ae@example.com"
            )
            column_type = await connection.fetchval(
                "SELECT data_type FROM information_schema.columns "
                "WHERE table_name = 'pilot_runs' AND column_name = 'run_id'"
            )

        assert saved["run_id"] == str(run_id)
        assert stored == run_id
        assert column_type == "uuid"

    async def test_round_trip_preserves_jsonb_and_created_at(
        self, pg_store: PilotStore
    ) -> None:
        payload = make_payload(
            classification={"objection_id": "3.2", "risk": "limited", "tags": ["a", "b"]},
            sources=[{"url": "https://example.com/a", "title": "Guidance"}],
        )
        saved = await pg_store.save_run("ae@example.com", payload)

        assert saved["created_at"] == "2026-03-01T12:00:00+00:00"
        fetched = await pg_store.get_run("ae@example.com", payload["run_id"])
        assert fetched == saved
        assert fetched is not None
        assert fetched["classification"]["tags"] == ["a", "b"]
        assert fetched["sources"] == payload["sources"]

    async def test_timestamps_are_timestamptz_in_utc(self, pg_store: PilotStore) -> None:
        saved = await pg_store.save_run("ae@example.com", make_payload())

        async with pg_store.pool.acquire() as connection:
            row = await connection.fetchrow(
                "SELECT created_at FROM pilot_runs WHERE run_id = $1",
                uuid.UUID(saved["run_id"]),
            )
            column_type = await connection.fetchval(
                "SELECT data_type FROM information_schema.columns "
                "WHERE table_name = 'pilot_runs' AND column_name = 'created_at'"
            )

        assert column_type == "timestamp with time zone"
        assert row is not None
        assert row["created_at"].utcoffset() == timedelta(0)
        assert row["created_at"].isoformat() == saved["created_at"]

    async def test_retention_hides_expired_runs_and_purge_removes_them(self) -> None:
        async with _pg_store(retention_days=30) as (store, clock):
            old = await store.save_run("ae@example.com", make_payload())
            clock.advance(days=20)
            fresh = await store.save_run("ae@example.com", make_payload())
            clock.advance(days=11)  # `old` is now 31 days old

            assert await store.get_run("ae@example.com", old["run_id"]) is None
            assert await store.get_run("ae@example.com", fresh["run_id"]) == fresh
            assert [item["run_id"] for item in await store.list_runs("ae@example.com")] == [
                fresh["run_id"]
            ]
            assert await store.purge_expired() == 1

    async def test_feedback_lifecycle_and_cascade(self, pg_store: PilotStore) -> None:
        saved = await pg_store.save_run("ae@example.com", make_payload())
        feedback_id = await pg_store.save_feedback(
            "ae@example.com", saved["run_id"], {"rating": 4, "helpful": True}
        )
        uuid.UUID(feedback_id)

        items = await pg_store.list_feedback("ae@example.com")
        assert [item["feedback_id"] for item in items] == [feedback_id]
        assert items[0]["run_id"] == saved["run_id"]
        assert items[0]["payload"] == {"rating": 4, "helpful": True}

        assert await pg_store.delete_run("ae@example.com", saved["run_id"]) == 1
        async with pg_store.pool.acquire() as connection:
            remaining = await connection.fetchval(
                "SELECT count(*) FROM pilot_feedback WHERE feedback_id = $1",
                uuid.UUID(feedback_id),
            )
        assert remaining == 0, "ON DELETE CASCADE must remove the feedback row"
        assert await pg_store.list_feedback("ae@example.com") == []

    async def test_save_feedback_rejects_a_missing_run(self, pg_store: PilotStore) -> None:
        with pytest.raises(KeyError):
            await pg_store.save_feedback("ae@example.com", str(uuid.uuid4()), {"rating": 1})

    async def test_tenant_isolation(self, pg_store: PilotStore) -> None:
        mine = await pg_store.save_run("ae@example.com", make_payload())
        theirs = await pg_store.save_run("ae-two@example.com", make_payload())

        assert await pg_store.get_run("ae-two@example.com", mine["run_id"]) is None
        assert await pg_store.list_feedback("ae-two@example.com") == []
        assert await pg_store.delete_run("ae-two@example.com", mine["run_id"]) == 0
        assert await pg_store.delete_user("ae-two@example.com") == 1
        assert await pg_store.get_run("ae@example.com", mine["run_id"]) == mine
        assert await pg_store.delete_run("ae@example.com", theirs["run_id"]) == 0

    async def test_delete_user_returns_an_accurate_count(
        self, pg_store: PilotStore
    ) -> None:
        for _ in range(3):
            await pg_store.save_run("ae@example.com", make_payload())
        saved = (await pg_store.list_runs("ae@example.com"))[0]
        await pg_store.save_feedback("ae@example.com", saved["run_id"], {"rating": 4})

        assert await pg_store.delete_user("ae@example.com") == 3
        assert await pg_store.delete_user("ae@example.com") == 0
        async with pg_store.pool.acquire() as connection:
            runs = await connection.fetchval("SELECT count(*) FROM pilot_runs")
            feedback = await connection.fetchval("SELECT count(*) FROM pilot_feedback")
        assert runs == 0
        assert feedback == 0

    async def test_run_maintenance_once_reports_and_is_idempotent(self) -> None:
        async with _pg_store(retention_days=30) as (store, clock):
            await store.save_run("ae@example.com", make_payload())
            clock.advance(days=31)

            assert await store.run_maintenance_once() == MaintenanceReport(1, 30)
            assert await store.run_maintenance_once() == MaintenanceReport(0, 30)

    async def test_upsert_replaces_a_run_and_refuses_to_move_tenants(
        self, pg_store: PilotStore
    ) -> None:
        run_id = str(uuid.uuid4())
        first = await pg_store.save_run("ae@example.com", make_payload(run_id))
        second = await pg_store.save_run(
            "ae@example.com", make_payload(run_id, answer="Revised answer.")
        )

        assert second["created_at"] == first["created_at"], "the fake clock is fixed"
        assert await pg_store.get_run("ae@example.com", run_id) == second
        with pytest.raises(PilotStoreConflictError):
            await pg_store.save_run("ae-two@example.com", make_payload(run_id))

    async def test_a_text_run_id_is_rejected_before_the_database(
        self, pg_store: PilotStore
    ) -> None:
        with pytest.raises(ValueError, match="run_id must be a UUID"):
            await pg_store.save_run("ae@example.com", {"run_id": "not-a-uuid"})

    async def test_idempotency_claim_is_visible_to_another_store_instance(
        self, pg_store: PilotStore
    ) -> None:
        """Two app instances on one database must not both answer a retry."""
        async with _pg_store() as (other, _clock):
            run_id = str(uuid.uuid4())
            assert await pg_store.reserve_idempotency("ae@example.com", "k", "hash") == (
                "new",
                None,
            )
            assert await other.reserve_idempotency("ae@example.com", "k", "hash") == (
                "pending",
                None,
            )
            await pg_store.save_run("ae@example.com", make_payload(run_id))
            await pg_store.bind_idempotency("ae@example.com", "k", run_id)

            state, replayed = await other.reserve_idempotency("ae@example.com", "k", "hash")
            assert (state, replayed) == ("replay", run_id)
            assert await other.get_run("ae@example.com", replayed) is not None
            # A different body under the same key is a conflict, not a replay.
            assert await other.reserve_idempotency("ae@example.com", "k", "other") == (
                "conflict",
                None,
            )
            # Another tenant is a separate namespace.
            assert await other.reserve_idempotency("two@example.com", "k", "hash") == (
                "new",
                None,
            )

    async def test_a_stale_claim_is_reclaimed_and_a_bound_one_is_not_released(
        self, pg_store: PilotStore
    ) -> None:
        run_id = str(uuid.uuid4())
        assert (await pg_store.reserve_idempotency("ae@example.com", "k", "hash"))[0] == "new"
        # Releasing an unbound claim frees the key for a corrected retry.
        await pg_store.release_idempotency("ae@example.com", "k")
        assert (await pg_store.reserve_idempotency("ae@example.com", "k", "hash"))[0] == "new"

        await pg_store.save_run("ae@example.com", make_payload(run_id))
        await pg_store.bind_idempotency("ae@example.com", "k", run_id)
        # A late release must never erase a completed replay.
        await pg_store.release_idempotency("ae@example.com", "k")
        assert await pg_store.reserve_idempotency("ae@example.com", "k", "hash") == (
            "replay",
            run_id,
        )
        with pytest.raises(KeyError):
            await pg_store.bind_idempotency("ae@example.com", "k", run_id)

    async def test_claims_expire_with_the_data_they_describe(
        self, pg_store: PilotStore
    ) -> None:
        run_id = str(uuid.uuid4())
        await pg_store.save_run("ae@example.com", make_payload(run_id))
        await pg_store.reserve_idempotency("ae@example.com", "k", "hash")
        await pg_store.bind_idempotency("ae@example.com", "k", run_id)
        await pg_store.reserve_idempotency("ae@example.com", "unbound", "hash")
        await pg_store.reserve_idempotency("two@example.com", "k", "hash")

        assert await pg_store.delete_user("ae@example.com") >= 1
        async with pg_store.pool.acquire() as connection:
            remaining = await connection.fetch(
                "SELECT email, idempotency_key FROM pilot_idempotency"
            )
        assert {row["email"] for row in remaining} == {"two@example.com"}
