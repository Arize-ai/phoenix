"""
Schema test for the migration that starts high-volume table ids just above the INT4 minimum.

On PostgreSQL, the id sequences of empty high-volume INT4 tables that have never handed out an
id start at -2147483647, doubling the INT4 headroom; -2147483648 stays free as the span id
floor. Any other sequence keeps going from where it was. SQLite rowids are 64-bit and are never
touched.
"""

from datetime import datetime, timezone
from secrets import token_hex
from typing import Literal, Optional

import pytest
from alembic.config import Config
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import AsyncEngine

from . import _down, _run_async, _up, _verify_clean_state

_DOWN = "438e9efc0025"
_UP = "8bdef5900d66"

_INT4_MIN_PLUS_ONE = -2147483647

_HIGH_VOLUME_TABLES = (
    "traces",
    "spans",
    "project_sessions",
)


def _insert_project(conn: Connection) -> int:
    project_id = conn.execute(
        text("INSERT INTO projects (name) VALUES (:name) RETURNING id"),
        {"name": f"project-{token_hex(8)}"},
    ).scalar_one()
    assert isinstance(project_id, int)
    return project_id


def _insert_trace(conn: Connection, project_id: int) -> int:
    now = datetime.now(timezone.utc)
    trace_rowid = conn.execute(
        text(
            """
            INSERT INTO traces (project_rowid, trace_id, start_time, end_time)
            VALUES (:project_id, :trace_id, :now, :now)
            RETURNING id
            """
        ),
        {"project_id": project_id, "trace_id": token_hex(16), "now": now},
    ).scalar_one()
    assert isinstance(trace_rowid, int)
    return trace_rowid


def _insert_span(conn: Connection, trace_rowid: int, span_rowid: Optional[int] = None) -> int:
    """Insert a span, letting the database assign its id unless ``span_rowid`` is given."""
    id_column, id_value = ("id, ", ":span_rowid, ") if span_rowid is not None else ("", "")
    now = datetime.now(timezone.utc)
    inserted_rowid = conn.execute(
        text(
            f"""
            INSERT INTO spans (
                {id_column}trace_rowid, span_id, name, span_kind, start_time, end_time,
                attributes, events, status_code, status_message,
                cumulative_error_count, cumulative_llm_token_count_prompt,
                cumulative_llm_token_count_completion
            )
            VALUES (
                {id_value}:trace_rowid, :span_id, 'span', 'INTERNAL', :now, :now,
                '{{}}', '[]', 'OK', '', 0, 0, 0
            )
            RETURNING id
            """
        ),
        {"span_rowid": span_rowid, "trace_rowid": trace_rowid, "span_id": token_hex(8), "now": now},
    ).scalar_one()
    assert isinstance(inserted_rowid, int)
    return inserted_rowid


def _sequence_states(
    conn: Connection, tables: tuple[str, ...]
) -> dict[str, tuple[int, int, int, bool]]:
    """Each table's id sequence as (start value, minimum value, last value, is called)."""
    states: dict[str, tuple[int, int, int, bool]] = {}
    for table in tables:
        sequence_name = conn.execute(
            text("SELECT pg_get_serial_sequence(:table, 'id')"), {"table": table}
        ).scalar_one()
        start_value, min_value = conn.execute(
            text(
                "SELECT seqstart, seqmin FROM pg_sequence WHERE seqrelid = CAST(:name AS regclass)"
            ),
            {"name": sequence_name},
        ).one()
        last_value, is_called = conn.execute(
            text(f"SELECT last_value, is_called FROM {sequence_name}")
        ).one()
        states[table] = (start_value, min_value, last_value, is_called)
    return states


def _insert_trace_and_span(conn: Connection) -> tuple[int, int]:
    trace_rowid = _insert_trace(conn, _insert_project(conn))
    span_rowid = _insert_span(conn, trace_rowid)
    conn.commit()
    return trace_rowid, span_rowid


async def test_new_deployment_starts_ids_at_int_min_on_postgresql(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: Literal["sqlite", "postgresql"],
    _schema: str,
) -> None:
    await _verify_clean_state(_engine, _schema)
    await _up(_engine, _alembic_config, _UP, _schema)

    def verify(conn: Connection) -> None:
        project_id = _insert_project(conn)
        first_trace = _insert_trace(conn, project_id)
        first_span = _insert_span(conn, first_trace)
        second_trace = _insert_trace(conn, project_id)
        second_span = _insert_span(conn, second_trace)
        conn.commit()
        assert project_id > 0
        if _db_backend == "postgresql":
            assert (first_trace, first_span) == (_INT4_MIN_PLUS_ONE, _INT4_MIN_PLUS_ONE)
            assert (second_trace, second_span) == (_INT4_MIN_PLUS_ONE + 1, _INT4_MIN_PLUS_ONE + 1)
        else:
            assert (first_trace, first_span) == (1, 1)
            assert (second_trace, second_span) == (2, 2)

    await _run_async(_engine, verify)


async def test_new_deployment_starts_every_high_volume_sequence_at_int_min(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: Literal["sqlite", "postgresql"],
    _schema: str,
) -> None:
    if _db_backend != "postgresql":
        pytest.skip("SQLite rowids have no sequence")
    await _verify_clean_state(_engine, _schema)
    await _up(_engine, _alembic_config, _UP, _schema)

    def verify(conn: Connection) -> None:
        untouched_tables = (
            "span_annotations",
            "trace_annotations",
            "document_annotations",
            "datasets",
        )
        assert _sequence_states(conn, (*_HIGH_VOLUME_TABLES, *untouched_tables, "projects")) == {
            **{
                table: (_INT4_MIN_PLUS_ONE, _INT4_MIN_PLUS_ONE, _INT4_MIN_PLUS_ONE, False)
                for table in _HIGH_VOLUME_TABLES
            },
            **{table: (1, 1, 1, False) for table in untouched_tables},
            "projects": (1, 1, 1, True),
        }

    await _run_async(_engine, verify)


@pytest.mark.parametrize(
    "used_tables", ["traces_only", "traces_and_explicit_span_id", "traces_and_deleted_span"]
)
async def test_used_sequences_keep_counting_up(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: Literal["sqlite", "postgresql"],
    _schema: str,
    used_tables: Literal["traces_only", "traces_and_explicit_span_id", "traces_and_deleted_span"],
) -> None:
    await _up(_engine, _alembic_config, _DOWN, _schema)

    def seed(conn: Connection) -> int:
        trace_rowid = _insert_trace(conn, _insert_project(conn))
        if used_tables == "traces_and_explicit_span_id":
            # An explicit id leaves the sequence uncalled on a table that is not empty.
            _insert_span(conn, trace_rowid, span_rowid=1000)
        elif used_tables == "traces_and_deleted_span":
            # An emptied table whose sequence has handed out an id.
            _insert_span(conn, trace_rowid)
            conn.execute(text("DELETE FROM spans"))
        conn.commit()
        return trace_rowid

    seeded_trace = await _run_async(_engine, seed)
    assert seeded_trace == 1

    await _up(_engine, _alembic_config, _UP, _schema)

    def verify(conn: Connection) -> None:
        next_trace = _insert_trace(conn, _insert_project(conn))
        next_span = _insert_span(conn, next_trace)
        conn.commit()
        assert next_trace == 2
        if used_tables == "traces_and_explicit_span_id":
            assert next_span == (1 if _db_backend == "postgresql" else 1001)
        elif used_tables == "traces_and_deleted_span":
            # SQLite reuses the deleted rowid; PostgreSQL's sequence moves on.
            assert next_span == (2 if _db_backend == "postgresql" else 1)
        elif _db_backend == "postgresql":
            assert next_span == _INT4_MIN_PLUS_ONE
        else:
            assert next_span == 1

    await _run_async(_engine, verify)


async def test_downgrade_restores_unused_sequences(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: Literal["sqlite", "postgresql"],
    _schema: str,
) -> None:
    await _up(_engine, _alembic_config, _UP, _schema)
    await _down(_engine, _alembic_config, _DOWN, _schema)

    if _db_backend == "postgresql":

        def verify(conn: Connection) -> None:
            assert _sequence_states(conn, _HIGH_VOLUME_TABLES) == {
                table: (1, 1, 1, False) for table in _HIGH_VOLUME_TABLES
            }

        await _run_async(_engine, verify)

    trace_rowid, span_rowid = await _run_async(_engine, _insert_trace_and_span)
    assert (trace_rowid, span_rowid) == (1, 1)


async def test_downgrade_leaves_sequences_that_handed_out_negative_ids(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: Literal["sqlite", "postgresql"],
    _schema: str,
) -> None:
    await _up(_engine, _alembic_config, _UP, _schema)
    await _run_async(_engine, _insert_trace_and_span)
    await _down(_engine, _alembic_config, _DOWN, _schema)

    trace_rowid, span_rowid = await _run_async(_engine, _insert_trace_and_span)
    await _up(_engine, _alembic_config, _UP, _schema)
    next_trace_rowid, next_span_rowid = await _run_async(_engine, _insert_trace_and_span)
    if _db_backend == "postgresql":
        assert (trace_rowid, span_rowid) == (_INT4_MIN_PLUS_ONE + 1, _INT4_MIN_PLUS_ONE + 1)
        assert (next_trace_rowid, next_span_rowid) == (
            _INT4_MIN_PLUS_ONE + 2,
            _INT4_MIN_PLUS_ONE + 2,
        )
    else:
        assert (trace_rowid, span_rowid) == (2, 2)
        assert (next_trace_rowid, next_span_rowid) == (3, 3)
