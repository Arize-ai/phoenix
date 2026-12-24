from __future__ import annotations

import asyncio
import logging
import weakref
from enum import Enum
from sqlite3 import Connection
from threading import Thread
from typing import Any, Callable, Literal, Mapping, Optional
from urllib.parse import parse_qs, urlencode

import aiosqlite
import numpy as np
import orjson
import sqlean
from sqlalchemy import URL, NullPool, event, make_url
from sqlalchemy.engine import Connection as SAConnection
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import AsyncAdaptedQueuePool
from typing_extensions import assert_never

from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.migrate import migrate_in_thread
from phoenix.db.models import init_models
from phoenix.db.pg_config import get_pg_config

SQLEAN_EXTENSIONS = ("text", "stats", "time", "crypto")

sqlean.extensions.enable(*SQLEAN_EXTENSIONS)

logger = logging.getLogger(__name__)

# Recycle pooled connections so server-side changes (revoked roles,
# rotated certs, rebalanced managed-Postgres LB backends) eventually
# propagate into the pool. Liveness is handled separately by
# pool_pre_ping; this knob is purely for bounded staleness, not
# correctness — PostgreSQL authenticates only at session startup and
# does not re-validate the credential for the life of the session.
# The specific value is arbitrary within the 30-minute-to-few-hours
# range where connection churn is cheap and staleness stays bounded.
_POOL_RECYCLE_SECONDS = 3300

# Reader connections kept open, and so also aiosqlite worker threads. WAL
# imposes no reader limit; this bounds threads.
_READ_POOL_SIZE = 8

# Extra connections opened past the pool when every reader is busy, closed
# again on return: they absorb a burst without holding threads for the process
# lifetime. Past them, callers wait rather than fail.
_READ_MAX_OVERFLOW = 8


# Settings scoped to one connection. Safe anywhere: none touches the file.
_CONNECTION_PRAGMAS = ("PRAGMA busy_timeout = 10000;",)

# Withheld from the migration connection. Alembic rewrites a table by copying it
# into a new one, dropping the original and renaming; with enforcement on, the
# drop deletes the original's rows first and every `ON DELETE CASCADE` child row
# goes with them. SQLite's own procedure for such a rewrite begins by turning
# this off.
_FOREIGN_KEY_PRAGMAS = ("PRAGMA foreign_keys = ON;",)

# Page cache, in KiB when negative. SQLite has no shared buffer pool, so each
# connection holds its own and the read pool multiplies it.
#
# The writer's is larger because the cache also holds dirty pages until commit,
# which sustained ingest depends on. Readers keep SQLite's default: a read
# holds no dirty pages, and its misses fall through to the OS page cache.
_WRITER_CACHE_PRAGMAS = ("PRAGMA cache_size = -32000;",)
_READER_CACHE_PRAGMAS = ("PRAGMA cache_size = -2000;",)

# Properties of the database file. `journal_mode` writes to its header, so a
# read-only connection cannot set these and inherits what a writing connection
# left. The migration connection creates the file, so applying them there puts
# the database in WAL before anything else opens it.
_DATABASE_PRAGMAS = (
    "PRAGMA journal_mode = WAL;",
    "PRAGMA synchronous = OFF;",
)


def _apply_pragmas(connection: Connection, statements: tuple[str, ...]) -> None:
    cursor = connection.cursor()
    try:
        for statement in statements:
            cursor.execute(statement)
    finally:
        cursor.close()


def set_sqlite_pragma(connection: Connection, _: Any) -> None:
    _apply_pragmas(
        connection,
        _CONNECTION_PRAGMAS + _FOREIGN_KEY_PRAGMAS + _WRITER_CACHE_PRAGMAS + _DATABASE_PRAGMAS,
    )


def set_sqlite_migration_pragma(connection: Connection, _: Any) -> None:
    """The writer's settings without foreign key enforcement.

    Alembic's table rewrites cannot run under it; see `_FOREIGN_KEY_PRAGMAS`.
    """
    _apply_pragmas(connection, _CONNECTION_PRAGMAS + _WRITER_CACHE_PRAGMAS + _DATABASE_PRAGMAS)


def get_printable_db_url(connection_str: str) -> str:
    return make_url(connection_str).render_as_string(hide_password=True)


def get_async_db_url(connection_str: str) -> URL:
    """
    Parses the database URL string and returns a URL object that is async
    """
    url = make_url(connection_str)
    if not url.database:
        raise ValueError("Failed to parse database from connection string")
    backend = SupportedSQLDialect(url.get_backend_name())
    if backend is SupportedSQLDialect.SQLITE:
        return url.set(drivername="sqlite+aiosqlite")
    elif backend is SupportedSQLDialect.POSTGRESQL:
        url = url.set(drivername="postgresql+asyncpg")
        # For some reason username and password cannot be parsed from the typical slot
        # So we need to parse them out manually
        if url.username and url.password:
            url = url.set(
                query={**url.query, "user": url.username, "password": url.password},
                password=None,
                username=None,
            )
        return url
    else:
        assert_never(backend)


SQLiteAccessMode = Literal["ro", "rw", "rwc", "memory"]


def _sqlite_target(database: Optional[str], query: Mapping[str, Any]) -> str:
    """The name SQLite opens, with the URL's query string reattached.

    Assembled from the URL's parts rather than its rendered form, which
    SQLAlchemy 2.1 percent-encodes: `:memory:` renders as `%3Amemory%3A`.
    """
    name = (database or ":memory:").removeprefix("file:")
    return f"{name}?{urlencode(query, doseq=True)}" if query else name


def sqlite_connection_factory(
    database: str,
    *,
    mode: SQLiteAccessMode = "rwc",
    uri: bool = True,
    iter_chunk_size: int = 64,
) -> Callable[[], aiosqlite.Connection]:
    """Build the connector SQLAlchemy calls to open one SQLite connection.

    sqlean rather than the standard library: Phoenix's extensions are loaded
    there, so a stdlib connection would offer a different set of functions.

    `mode` is fixed when the file is opened and cannot be imposed afterwards,
    so it is the only place read-only-ness can be established; `ro` refuses
    writes beneath every layer of application code.

    It defaults to `rwc` because connections open lazily: an engine built
    before migrations run may still connect first, and `rw` against a database
    that does not exist yet fails. Use `rw` only where the file is known to
    exist.
    """

    def connect() -> aiosqlite.Connection:
        # `mode` is a URI query parameter, so it only applies when the target is
        # parsed as a URI. Appended to a plain path it becomes part of the
        # filename instead.
        target = _sqlite_connection_target(database, mode=mode, uri=uri)
        conn = aiosqlite.Connection(
            lambda: sqlean.connect(target, uri=uri),
            iter_chunk_size=iter_chunk_size,
        )
        # aiosqlite>=0.22 moved the worker to Connection._thread; SQLAlchemy's
        # aiosqlite dialect daemonizes it only when it creates the connection
        # itself, not when an async_creator is used.
        conn._thread.daemon = True
        return conn

    return connect


def _sqlite_connection_target(
    database: str,
    *,
    mode: SQLiteAccessMode,
    uri: bool,
) -> str:
    if not uri:
        return database
    separator = "&" if "?" in database else "?"
    return f"file:{database}{separator}mode={mode}"


def _is_shared_memory_sqlite_target(database: str) -> bool:
    if not database.startswith(":memory:"):
        return False
    query = database.split("?", 1)[1] if "?" in database else ""
    return parse_qs(query).get("cache") == ["shared"]


def _anchor_shared_memory_sqlite_database(engine: AsyncEngine, database: str) -> None:
    """Keep a shared-cache `:memory:` database alive for the engine's lifetime.

    SQLite destroys an in-memory database when its last connection closes. The
    write pool holds a single connection, so invalidating that connection would
    otherwise drop every table. The anchor uses the same URI as the pool.
    """
    target = _sqlite_connection_target(database, mode="rwc", uri=True)
    # Dispose can run on a different thread than the one that created the engine.
    anchor = sqlean.connect(target, uri=True, check_same_thread=False)
    close_anchor = weakref.finalize(engine.sync_engine, anchor.close)

    def _close_anchor_on_dispose(_engine: Engine) -> None:
        close_anchor()

    event.listen(engine.sync_engine, "engine_disposed", _close_anchor_on_dispose)


def set_sqlite_read_pragma(connection: Connection, _: Any) -> None:
    """Connection settings for the read pool.

    A `mode=ro` connection fails on `PRAGMA journal_mode = WAL`, so a read
    engine inherits the journal mode the writer set and cannot set it itself.
    """
    _apply_pragmas(connection, _CONNECTION_PRAGMAS + _FOREIGN_KEY_PRAGMAS + _READER_CACHE_PRAGMAS)


def _disable_implicit_transactions(connection: Connection, _: Any) -> None:
    """Hand transaction control to SQLAlchemy.

    pysqlite opens a transaction before DML but never before SELECT, so a
    session left to the driver runs each read in autocommit.
    """
    connection.isolation_level = None


def _begin_sqlite_transaction(connection: SAConnection) -> None:
    """Keep reads and savepoints in a real outer transaction.

    Deferred BEGIN also works on read-only connections. Readers retain their
    WAL snapshot, and releasing a savepoint cannot commit the outer transaction.
    """
    connection.exec_driver_sql("BEGIN")


def configure_sqlite_transactions(engine: AsyncEngine) -> None:
    """Make SQLAlchemy start SQLite transactions explicitly."""
    event.listen(engine.sync_engine, "connect", _disable_implicit_transactions)
    event.listen(engine.sync_engine, "begin", _begin_sqlite_transaction)


def aio_sqlite_read_engine(url: URL, log_to_stdout: bool = False) -> Optional[AsyncEngine]:
    """A read-only engine giving each concurrent reader its own connection.

    The primary engine serves every session from a single pooled connection, so
    reads routed there queue behind each other and behind writes. Here each
    session owns its connection and concurrent reads proceed in parallel.

    `mode=ro` also means writes are refused by the engine rather than by
    convention.

    None for in-memory databases: a second connection to `:memory:` opens a
    different, empty database.
    """
    database = _sqlite_target(url.database, url.query)
    if database.startswith(":memory:"):
        return None

    # Persistent connections, not one per checkout: each open spawns an
    # aiosqlite worker thread, whose cost dominates a short read.
    #
    # pool_timeout=None so a caller past the pool waits rather than fails: a
    # burst is answered slowly instead of rejected. The cost is that a
    # connection held indefinitely stalls its waiters.
    #
    # pre_ping is off because the target is a local file, with no network for
    # a connection to go stale across.
    engine = create_async_engine(
        url=url,
        echo=log_to_stdout,
        json_serializer=_dumps,
        hide_parameters=True,
        async_creator=sqlite_connection_factory(database, mode="ro"),
        pool_size=_READ_POOL_SIZE,
        max_overflow=_READ_MAX_OVERFLOW,
        pool_timeout=None,
        pool_pre_ping=False,
    )
    event.listen(engine.sync_engine, "connect", set_sqlite_read_pragma)
    configure_sqlite_transactions(engine)
    return engine


def create_engine(
    connection_str: str,
    migrate: bool = True,
    log_to_stdout: bool = False,
    log_migrations: bool = True,
) -> AsyncEngine:
    """
    Factory to create a SQLAlchemy engine from a URL string.
    """
    url = make_url(connection_str)
    if not url.database:
        raise ValueError("Failed to parse database from connection string")
    backend = SupportedSQLDialect(url.get_backend_name())
    url = get_async_db_url(url.render_as_string(hide_password=False))
    if backend is SupportedSQLDialect.SQLITE:
        return aio_sqlite_engine(
            url=url,
            migrate=migrate,
            log_to_stdout=log_to_stdout,
            log_migrations=log_migrations,
        )
    elif backend is SupportedSQLDialect.POSTGRESQL:
        return aio_postgresql_engine(
            url=url,
            migrate=migrate,
            log_to_stdout=log_to_stdout,
            log_migrations=log_migrations,
        )
    else:
        assert_never(backend)


def aio_sqlite_engine(
    url: URL,
    migrate: bool = True,
    shared_cache: bool = True,
    log_to_stdout: bool = False,
    log_migrations: bool = True,
) -> AsyncEngine:
    database = _sqlite_target(url.database, url.query)
    if database.startswith(":memory:") and shared_cache:
        database = _sqlite_target(":memory:", {**url.query, "cache": "shared"})

    engine = create_async_engine(
        url=url,
        echo=log_to_stdout,
        json_serializer=_dumps,
        hide_parameters=True,
        # rwc, not rw. Connections are lazy, so this engine can open before the
        # migration engine has created the file, and `rw` against a database
        # that does not exist yet fails.
        async_creator=sqlite_connection_factory(database, mode="rwc"),
        # One connection, checked out exclusively. Not StaticPool, which also
        # holds one connection but hands it to every caller at once: aiosqlite
        # serialises statements rather than transactions, so concurrent
        # sessions would interleave their BEGIN/COMMIT spans. Exclusive
        # checkout is what keeps a session's transaction its own.
        #
        # poolclass is explicit because the SQLite dialect otherwise defaults
        # :memory: to StaticPool and rejects the sizing arguments.
        poolclass=AsyncAdaptedQueuePool,
        pool_size=1,
        max_overflow=0,
        # Writers queue indefinitely rather than being rejected. The 30s
        # default would turn slow-under-contention into fails-under-contention.
        pool_timeout=None,
    )
    event.listen(engine.sync_engine, "connect", set_sqlite_pragma)
    configure_sqlite_transactions(engine)
    if _is_shared_memory_sqlite_target(database):
        _anchor_shared_memory_sqlite_database(engine, database)
    if not migrate:
        return engine
    if database.startswith(":memory:"):
        _init_memory_models(engine)
    else:
        migration_engine = sqlite_migration_engine(url, echo=log_migrations)
        migrate_in_thread(migration_engine, log_migrations=log_migrations)
    return engine


def sqlite_migration_engine(url: URL, echo: bool = False) -> AsyncEngine:
    if url.get_driver_name() != "aiosqlite":
        url = url.set(drivername="sqlite+aiosqlite")
    engine = create_async_engine(
        url=url,
        json_serializer=_dumps,
        hide_parameters=True,
        # rwc: the migration engine is the only one that creates the file.
        async_creator=sqlite_connection_factory(
            _sqlite_target(url.database, url.query), mode="rwc"
        ),
        poolclass=NullPool,
        echo=echo,
    )
    event.listen(engine.sync_engine, "connect", set_sqlite_migration_pragma)
    # Without an explicit BEGIN, pysqlite commits each DDL statement that precedes
    # the first DML one, so a failed migration would leave its schema changes behind.
    configure_sqlite_transactions(engine)
    return engine


def _init_memory_models(engine: AsyncEngine) -> None:
    """
    Create the tables for an in-memory SQLite engine, returning only
    after they exist so the engine is safe to query immediately.

    This is a sync function, so it cannot await ``init_models``. There
    are two cases:

    - No event loop is running in this thread (e.g. server startup):
      ``asyncio.run`` executes the coroutine right here.
    - A loop is already running (e.g. ``launch_app`` in a notebook):
      ``asyncio.run`` would raise, and scheduling ``init_models`` as a
      task on the caller's loop would not run it until the caller next
      yields — the engine could be queried before its tables exist. So
      a short-lived helper thread runs the coroutine on its own fresh
      loop, and the caller blocks on ``join()``. Blocking that loop is
      acceptable: this happens once, at engine creation, and creating
      tables in an in-memory database is fast.

    In both cases the pool's single aiosqlite connection is created on
    an event loop that is closed by the time the application uses the
    engine on its own loop. That is safe because aiosqlite
    does not bind a connection to the loop it was created on: each
    operation creates a fresh future on whatever loop is current at
    call time, and the actual SQLite work runs on aiosqlite's dedicated
    worker thread either way.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(init_models(engine))
        return

    exc: BaseException | None = None

    def run() -> None:
        nonlocal exc
        try:
            asyncio.run(init_models(engine))
        except BaseException as error:
            exc = error

    thread = Thread(target=run, name="sqlite-init-models")
    thread.start()
    thread.join()
    if exc is not None:
        raise exc


def aio_postgresql_engine(
    url: URL,
    migrate: bool = True,
    log_to_stdout: bool = False,
    log_migrations: bool = True,
) -> AsyncEngine:
    from phoenix.config import (
        get_env_postgres_use_aws_iam_auth,
        get_env_postgres_use_azure_managed_identity,
    )

    use_aws = get_env_postgres_use_aws_iam_auth()
    use_azure = get_env_postgres_use_azure_managed_identity()
    if use_aws and use_azure:
        raise ValueError(
            "Cannot enable both AWS IAM and Azure managed identity authentication simultaneously. "
            "Set only one."
        )
    asyncpg_url, asyncpg_args = get_pg_config(url, enforce_ssl=use_aws or use_azure)
    plan_on_connect = "plan_cache_mode" not in asyncpg_args.get("server_settings", {})

    # pool_pre_ping issues a `SELECT 1` on each pool checkout and discards
    # the connection if it fails, so callers don't get a stale connection
    # that was silently dropped by an upstream LB, a server failover, or a
    # DBA-initiated termination. The ping is skipped on freshly-created
    # connections, so the cost is paid only on reused ones.
    if use_azure:
        from phoenix.db.azure_auth import create_azure_engine

        logger.info("Azure managed identity enabled for PostgreSQL connections")
        engine = create_azure_engine(
            asyncpg_url,
            asyncpg_args,
            echo=log_to_stdout,
            json_serializer=_dumps,
            hide_parameters=True,
            pool_pre_ping=True,
            pool_recycle=_POOL_RECYCLE_SECONDS,
        )
    elif use_aws:
        from phoenix.db.aws_auth import create_aws_engine

        logger.info("AWS IAM authentication enabled for PostgreSQL connections")
        engine = create_aws_engine(
            asyncpg_url,
            asyncpg_args,
            echo=log_to_stdout,
            json_serializer=_dumps,
            hide_parameters=True,
            pool_pre_ping=True,
            pool_recycle=_POOL_RECYCLE_SECONDS,
        )
    else:
        engine = create_async_engine(
            url=asyncpg_url,
            connect_args=asyncpg_args,
            echo=log_to_stdout,
            json_serializer=_dumps,
            hide_parameters=True,
            pool_pre_ping=True,
            pool_recycle=_POOL_RECYCLE_SECONDS,
        )

    if plan_on_connect:
        _plan_every_execution_on_connect(engine)
    if not migrate:
        return engine

    # Migration engines use NullPool: every checkout opens a fresh
    # connection and disposes it on return, so pool_pre_ping and
    # pool_recycle have no role — there is no reused or long-lived
    # connection to guard. The Azure branch deliberately constructs a
    # second engine (not shares the primary) so each engine owns its own
    # `DefaultAzureCredential` bound to the loop that will use it; see
    # `create_azure_engine` for the affinity invariant.
    if use_azure:
        from phoenix.db.azure_auth import create_azure_engine

        migration_engine = create_azure_engine(
            asyncpg_url,
            asyncpg_args,
            echo=log_migrations,
            json_serializer=_dumps,
            hide_parameters=True,
            poolclass=NullPool,
        )
    elif use_aws:
        from phoenix.db.aws_auth import create_aws_engine

        migration_engine = create_aws_engine(
            asyncpg_url,
            asyncpg_args,
            echo=log_migrations,
            json_serializer=_dumps,
            hide_parameters=True,
            poolclass=NullPool,
        )
    else:
        migration_engine = create_async_engine(
            url=asyncpg_url,
            connect_args=asyncpg_args,
            echo=log_migrations,
            json_serializer=_dumps,
            hide_parameters=True,
            poolclass=NullPool,
        )
    if plan_on_connect:
        _plan_every_execution_on_connect(migration_engine)
    migrate_in_thread(migration_engine, log_migrations=log_migrations)
    return engine


def _plan_every_execution_on_connect(engine: AsyncEngine) -> None:
    event.listen(engine.sync_engine, "connect", _set_plan_cache_mode, insert=True)


def _set_plan_cache_mode(dbapi_connection: Any, _: Any) -> None:
    # A prepared statement reused on a connection can switch to a generic plan after five runs.
    # For time-range aggregates that plan read every project's spans in the range, tens to
    # hundreds of times the work of a plan made with the actual values. Set in autocommit, so
    # the pool's rollback on return cannot undo it.
    autocommit = dbapi_connection.autocommit
    dbapi_connection.autocommit = True
    cursor = dbapi_connection.cursor()
    cursor.execute("SET plan_cache_mode = force_custom_plan")
    cursor.close()
    dbapi_connection.autocommit = autocommit


def _dumps(obj: Any) -> str:
    return orjson.dumps(obj, default=_default).decode()


def _default(obj: Any) -> Any:
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.integer, np.floating, np.bool_)):
        return obj.item()
    if isinstance(obj, Enum):
        return obj.value
    raise TypeError(f"Object of type {type(obj).__name__} is not serializable")
