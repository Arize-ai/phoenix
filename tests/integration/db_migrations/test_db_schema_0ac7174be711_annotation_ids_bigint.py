"""
Schema test for the migration that widens span, trace and document annotation ids to BIGINT on
PostgreSQL: the id column and its sequence both become BIGINT, so new ids continue past the INT4
maximum and the ORM can look them up, and existing rows keep their ids in both directions.
SQLite rowids are already 64-bit.
"""

from datetime import datetime, timezone
from secrets import token_hex
from typing import Callable, Literal, Union

import pytest
from alembic.config import Config
from sqlalchemy import Connection, select, text
from sqlalchemy.ext.asyncio import AsyncEngine

from phoenix.db import models

from . import _down, _run_async, _up, _verify_clean_state

_DOWN = "8bdef5900d66"
_UP = "0ac7174be711"

_INT4_MAX = 2147483647

_ANNOTATION_MODELS: dict[
    str,
    Union[
        type[models.SpanAnnotation], type[models.TraceAnnotation], type[models.DocumentAnnotation]
    ],
] = {
    "span_annotations": models.SpanAnnotation,
    "trace_annotations": models.TraceAnnotation,
    "document_annotations": models.DocumentAnnotation,
}
_ANNOTATION_TABLES = tuple(_ANNOTATION_MODELS)


def _insert_trace_and_span(conn: Connection) -> tuple[int, int]:
    now = datetime.now(timezone.utc)
    project_id = conn.execute(
        text("INSERT INTO projects (name) VALUES (:name) RETURNING id"),
        {"name": f"project-{token_hex(8)}"},
    ).scalar_one()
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
    span_rowid = conn.execute(
        text(
            """
            INSERT INTO spans (
                trace_rowid, span_id, name, span_kind, start_time, end_time,
                attributes, events, status_code, status_message,
                cumulative_error_count, cumulative_llm_token_count_prompt,
                cumulative_llm_token_count_completion
            )
            VALUES (
                :trace_rowid, :span_id, 'span', 'INTERNAL', :now, :now,
                '{}', '[]', 'OK', '', 0, 0, 0
            )
            RETURNING id
            """
        ),
        {"trace_rowid": trace_rowid, "span_id": token_hex(8), "now": now},
    ).scalar_one()
    assert isinstance(trace_rowid, int) and isinstance(span_rowid, int)
    return trace_rowid, span_rowid


def _insert_annotation(conn: Connection, table: str, trace_rowid: int, span_rowid: int) -> int:
    parent_columns, parent_values = {
        "span_annotations": ("span_rowid", ":span_rowid"),
        "trace_annotations": ("trace_rowid", ":trace_rowid"),
        "document_annotations": ("span_rowid, document_position", ":span_rowid, 0"),
    }[table]
    annotation_id = conn.execute(
        text(
            f"""
            INSERT INTO {table} ({parent_columns}, name, metadata, annotator_kind, identifier, source)
            VALUES ({parent_values}, :name, '{{}}', 'LLM', '', 'API')
            RETURNING id
            """
        ),
        {"trace_rowid": trace_rowid, "span_rowid": span_rowid, "name": token_hex(8)},
    ).scalar_one()
    assert isinstance(annotation_id, int)
    return annotation_id


def _id_types(conn: Connection) -> dict[str, tuple[str, str]]:
    """Each annotation table's id column type and id sequence type."""
    id_types: dict[str, tuple[str, str]] = {}
    for table in _ANNOTATION_TABLES:
        column_type = conn.execute(
            text(
                """
                SELECT data_type FROM information_schema.columns
                WHERE table_schema = current_schema()
                AND table_name = :table AND column_name = 'id'
                """
            ),
            {"table": table},
        ).scalar_one()
        sequence_type = conn.execute(
            text(
                """
                SELECT format_type(seqtypid, NULL) FROM pg_sequence
                WHERE seqrelid = CAST(pg_get_serial_sequence(:table, 'id') AS regclass)
                """
            ),
            {"table": table},
        ).scalar_one()
        id_types[table] = (column_type, sequence_type)
    return id_types


async def test_annotation_ids_continue_past_the_int4_maximum(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: Literal["sqlite", "postgresql"],
    _schema: str,
) -> None:
    if _db_backend != "postgresql":
        pytest.skip("SQLite rowids are already 64-bit")
    await _verify_clean_state(_engine, _schema)
    await _up(_engine, _alembic_config, _DOWN, _schema)

    def seed(conn: Connection) -> tuple[int, int, dict[str, int]]:
        trace_rowid, span_rowid = _insert_trace_and_span(conn)
        annotation_ids = {
            table: _insert_annotation(conn, table, trace_rowid, span_rowid)
            for table in _ANNOTATION_TABLES
        }
        conn.commit()
        return trace_rowid, span_rowid, annotation_ids

    trace_rowid, span_rowid, annotation_ids = await _run_async(_engine, seed)

    def verify_types_and_rows(column_and_sequence_type: str) -> Callable[[Connection], None]:
        def verify(conn: Connection) -> None:
            assert _id_types(conn) == {
                table: (column_and_sequence_type, column_and_sequence_type)
                for table in _ANNOTATION_TABLES
            }
            for table, annotation_id in annotation_ids.items():
                assert conn.execute(
                    text(f"SELECT EXISTS (SELECT 1 FROM {table} WHERE id = :id)"),
                    {"id": annotation_id},
                ).scalar_one()

        return verify

    await _up(_engine, _alembic_config, _UP, _schema)
    await _run_async(_engine, verify_types_and_rows("bigint"))
    await _down(_engine, _alembic_config, _DOWN, _schema)
    await _run_async(_engine, verify_types_and_rows("integer"))
    await _up(_engine, _alembic_config, _UP, _schema)

    def insert_past_the_int4_maximum(conn: Connection) -> None:
        for table, model in _ANNOTATION_MODELS.items():
            conn.execute(
                text("SELECT setval(pg_get_serial_sequence(:table, 'id'), :value)"),
                {"table": table, "value": _INT4_MAX},
            )
            annotation_id = _insert_annotation(conn, table, trace_rowid, span_rowid)
            assert annotation_id == _INT4_MAX + 1
            # The ORM binds ids with the mapped type, so an INTEGER mapping fails here.
            assert (
                conn.execute(select(model.id).where(model.id == annotation_id)).scalar_one()
                == annotation_id
            )
        conn.commit()

    await _run_async(_engine, insert_past_the_int4_maximum)
