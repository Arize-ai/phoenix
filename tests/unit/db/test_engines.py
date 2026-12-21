import asyncio
from pathlib import Path
from unittest import mock

import pytest
import sqlean
from alembic import command
from alembic.config import Config
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

import phoenix.db
from phoenix.db.engines import (
    aio_sqlite_engine,
    aio_sqlite_read_engine,
    get_async_db_url,
    set_sqlite_migration_pragma,
    sqlite_migration_engine,
)


def test_get_async_sqlite_db_url() -> None:
    connection_str = "sqlite:///phoenix.db"
    url = get_async_db_url(connection_str)
    assert url.drivername == "sqlite+aiosqlite"
    assert url.database == "phoenix.db"


def test_get_async_postgresql_db_url() -> None:
    # Test credentials as url params
    connection_str = "postgresql://user:password@localhost:5432/phoenix?ssl=require"
    url = get_async_db_url(connection_str)
    assert url.drivername == "postgresql+asyncpg"
    assert url.database == "phoenix"
    assert url.host == "localhost"
    assert url.query["user"] == "user"
    assert url.query["password"] == "password"
    assert url.query["ssl"] == "require"

    # Test credentials as part of the url
    connection_str = "postgresql://user:password@localhost:5432/phoenix"
    url = get_async_db_url(connection_str)
    assert url.drivername == "postgresql+asyncpg"
    assert url.database == "phoenix"
    assert url.host == "localhost"
    # NB(mikeldking): No idea why this fails to authenticate
    assert url.query["user"] == "user"
    assert url.query["password"] == "password"


async def test_memory_sqlite_models_are_ready_when_created_inside_running_loop() -> None:
    engine = aio_sqlite_engine(get_async_db_url("sqlite:///:memory:"), migrate=True)
    try:
        async with engine.connect() as conn:
            # The default project row is inserted at the end of init_models,
            # so its presence proves initialization ran to completion before
            # the engine was returned.
            name = await conn.scalar(text("select name from projects"))
        assert name == "default"
    finally:
        await engine.dispose()


async def test_memory_sqlite_init_failure_propagates_to_caller() -> None:
    async def fail(_engine: object) -> None:
        raise RuntimeError("init failed")

    with mock.patch("phoenix.db.engines.init_models", fail):
        with pytest.raises(RuntimeError, match="init failed"):
            aio_sqlite_engine(get_async_db_url("sqlite:///:memory:"), migrate=True)


# sqlite_connection_factory opens this URI for aio_sqlite_engine's default
# in-memory target (`:memory:?cache=shared`, mode=rwc).
_SHARED_MEMORY_SQLITE_URI = "file::memory:?cache=shared&mode=rwc"


def _shared_memory_table_names() -> set[str]:
    connection = sqlean.connect(_SHARED_MEMORY_SQLITE_URI, uri=True)
    try:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        return {str(row[0]) for row in rows}
    finally:
        connection.close()


async def test_memory_sqlite_keeps_tables_after_pooled_connection_invalidation() -> None:
    engine = aio_sqlite_engine(get_async_db_url("sqlite:///:memory:"), migrate=True)
    try:
        async with engine.begin() as connection:
            await connection.execute(text("CREATE TABLE anchor_probe (value TEXT)"))
            await connection.execute(text("INSERT INTO anchor_probe VALUES ('kept')"))
        async with engine.connect() as connection:
            # Cancelled statements and timeouts invalidate the sole pooled
            # connection; the next checkout must still see the same database.
            await connection.invalidate()
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            assert await session.scalar(text("SELECT name FROM projects")) == "default"
            assert await session.scalar(text("SELECT value FROM anchor_probe")) == "kept"
    finally:
        await engine.dispose()


async def test_memory_sqlite_dispose_releases_in_memory_database() -> None:
    engine = aio_sqlite_engine(get_async_db_url("sqlite:///:memory:"), migrate=True)
    async with engine.begin() as connection:
        await connection.execute(text("CREATE TABLE anchor_probe (value TEXT)"))
        await connection.execute(text("INSERT INTO anchor_probe VALUES ('kept')"))
    await engine.dispose()

    assert "anchor_probe" not in _shared_memory_table_names()
    assert "projects" not in _shared_memory_table_names()

    successor = aio_sqlite_engine(get_async_db_url("sqlite:///:memory:"), migrate=True)
    try:
        async with successor.connect() as connection:
            assert await connection.scalar(text("SELECT name FROM projects")) == "default"
            leftover = await connection.scalar(
                text(
                    "SELECT COUNT(*) FROM sqlite_master "
                    "WHERE type = 'table' AND name = 'anchor_probe'"
                )
            )
        assert leftover == 0
    finally:
        await successor.dispose()


def test_migration_pragma_leaves_foreign_keys_off() -> None:
    # Alembic rewrites a table by dropping the original, which cascades to child
    # rows while enforcement is on. Completing the pragma set here would delete
    # every API key and token on the next such migration.
    connection = sqlean.connect(":memory:")
    try:
        set_sqlite_migration_pragma(connection, None)
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 0
    finally:
        connection.close()


async def test_migrated_sqlite_file_is_in_wal_mode(tmp_path: Path) -> None:
    path = tmp_path / "phoenix.db"
    engine = aio_sqlite_engine(
        get_async_db_url(f"sqlite:///{path}"), migrate=True, log_migrations=False
    )
    try:
        # Checked without connecting the engine: the migration connection creates
        # the file, and a mode=ro reader cannot set the journal mode itself.
        connection = sqlean.connect(str(path))
        try:
            assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        finally:
            connection.close()
    finally:
        await engine.dispose()


@pytest.mark.postgres_only
async def test_postgresql_connections_plan_every_execution_with_its_parameters(
    postgresql_engine: AsyncEngine,
) -> None:
    async with postgresql_engine.connect() as conn:
        assert await conn.scalar(text("SHOW plan_cache_mode")) == "force_custom_plan"


@pytest.mark.postgres_only
async def test_postgresql_connection_plans_every_execution_after_a_rolled_back_transaction(
    postgresql_engine: AsyncEngine,
) -> None:
    async with postgresql_engine.connect() as conn:
        pid = await conn.scalar(text("SELECT pg_backend_pid()"))
        await conn.rollback()
    async with postgresql_engine.connect() as conn:
        assert await conn.scalar(text("SELECT pg_backend_pid()")) == pid
        assert await conn.scalar(text("SHOW plan_cache_mode")) == "force_custom_plan"


async def test_sqlite_read_session_holds_one_snapshot(tmp_path: Path) -> None:
    path = tmp_path / "phoenix.db"
    setup = sqlean.connect(str(path))
    setup.execute("PRAGMA journal_mode = WAL")
    setup.execute("create table t (x int)")
    setup.execute("insert into t values (1)")
    setup.commit()
    setup.close()

    engine = aio_sqlite_read_engine(get_async_db_url(f"sqlite:///{path}"))
    assert engine is not None
    try:
        async with async_sessionmaker(engine, expire_on_commit=False).begin() as session:
            before = await session.scalar(text("select count(*) from t"))
            # Committed by another connection while the session is open. Without
            # an explicit BEGIN the next statement takes a fresh WAL read mark
            # and counts it, so the two reads disagree within one session.
            writer = sqlean.connect(str(path))
            writer.execute("insert into t values (2)")
            writer.commit()
            writer.close()
            after = await session.scalar(text("select count(*) from t"))
        assert before == 1
        assert after == 1
    finally:
        await engine.dispose()


async def test_sqlite_fixture_rolls_back_released_savepoint(sqlite_engine: AsyncEngine) -> None:
    async with sqlite_engine.begin() as connection:
        await connection.execute(text("create temp table values_to_rollback (value int)"))
    with pytest.raises(RuntimeError, match="abort outer transaction"):
        async with sqlite_engine.begin() as connection:
            async with connection.begin_nested():
                await connection.execute(text("insert into values_to_rollback values (1)"))
            raise RuntimeError("abort outer transaction")
    async with sqlite_engine.connect() as connection:
        assert await connection.scalar(text("select count(*) from values_to_rollback")) == 0


async def test_sqlite_savepoint_release_keeps_writes_private_until_outer_commit(
    tmp_path: Path,
) -> None:
    url = get_async_db_url(f"sqlite:///{tmp_path / 'transaction.db'}")
    writer = aio_sqlite_engine(url, migrate=False)
    reader = aio_sqlite_read_engine(url)
    assert reader is not None
    waiting_writer: asyncio.Task[None] | None = None
    try:
        async with writer.begin() as connection:
            await connection.execute(text("create table values_to_commit (value int)"))
        sessions = async_sessionmaker(writer, expire_on_commit=False)
        attempted = asyncio.Event()

        async def write_after_batch() -> None:
            attempted.set()
            async with sessions.begin() as session:
                await session.execute(text("insert into values_to_commit values (2)"))

        async with sessions.begin() as session:
            async with session.begin_nested():
                await session.execute(text("insert into values_to_commit values (1)"))
            waiting_writer = asyncio.create_task(write_after_batch())
            await asyncio.wait_for(attempted.wait(), timeout=10)
            async with reader.connect() as connection:
                assert await connection.scalar(text("select count(*) from values_to_commit")) == 0
            assert not waiting_writer.done()
        await asyncio.wait_for(waiting_writer, timeout=10)
        async with reader.connect() as connection:
            assert set(await connection.scalars(text("select value from values_to_commit"))) == {
                1,
                2,
            }
    finally:
        if waiting_writer is not None and not waiting_writer.done():
            waiting_writer.cancel()
            await asyncio.gather(waiting_writer, return_exceptions=True)
        await reader.dispose()
        await writer.dispose()


async def test_sqlite_migration_rollback_undoes_schema_changes(tmp_path: Path) -> None:
    path = tmp_path / "phoenix.db"
    setup = sqlean.connect(str(path))
    setup.execute("CREATE TABLE t (x INTEGER)")
    setup.execute("CREATE INDEX ix_t ON t (x)")
    setup.commit()
    setup.close()

    engine = sqlite_migration_engine(make_url(f"sqlite:///{path}"))
    try:
        async with engine.connect() as conn:
            transaction = await conn.begin()
            # Schema changes before the first data statement, as in a batch table rewrite.
            await conn.exec_driver_sql("DROP INDEX ix_t")
            await conn.exec_driver_sql("CREATE TABLE u (x INTEGER)")
            await conn.exec_driver_sql("INSERT INTO u SELECT x FROM t")
            await transaction.rollback()
        async with engine.connect() as conn:
            schema_objects = (
                await conn.execute(text("SELECT type, name FROM sqlite_master ORDER BY name"))
            ).all()
    finally:
        await engine.dispose()
    assert [tuple(row) for row in schema_objects] == [("index", "ix_t"), ("table", "t")]


def test_standalone_alembic_sqlite_url_migrates_via_sqlean(tmp_path: Path) -> None:
    path = tmp_path / "standalone.db"
    assert phoenix.db.__file__ is not None
    root = Path(phoenix.db.__file__).parent
    cfg = Config(root / "alembic.ini")
    cfg.set_main_option("script_location", str(root / "migrations"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    command.upgrade(cfg, "head")

    async def verify() -> None:
        engine = sqlite_migration_engine(make_url(f"sqlite:///{path}"))
        try:
            async with engine.connect() as conn:
                assert await conn.scalar(text("SELECT count(*) FROM alembic_version")) == 1
                assert (
                    await conn.scalar(text("SELECT median(value) FROM (SELECT 2.0 AS value)"))
                    == 2.0
                )
        finally:
            await engine.dispose()

    asyncio.run(verify())
