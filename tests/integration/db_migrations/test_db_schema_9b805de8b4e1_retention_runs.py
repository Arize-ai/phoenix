"""
Schema test for the project trace retention runs migration.

The migration only adds a table that records each application of a retention policy, with an
index on when it ran. A run outlives its policy: deleting the policy sets its ``policy_id`` to
NULL. The deleted counts hold values past a 32-bit integer.
"""

from datetime import datetime, timezone
from typing import Literal, Optional

import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import AsyncEngine

from . import _down, _run_async, _up, _verify_clean_state

_DOWN = "0ac7174be711"
_UP = "9b805de8b4e1"
_TABLE = "project_trace_retention_runs"
_NUM_SPANS_PAST_INT32 = 3 * 2**31


async def test_project_trace_retention_runs_schema(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: Literal["sqlite", "postgresql"],
    _schema: str,
) -> None:
    await _verify_clean_state(_engine, _schema)
    await _up(_engine, _alembic_config, _DOWN, _schema)
    assert not await _run_async(_engine, lambda conn: sa.inspect(conn).has_table(_TABLE))

    await _up(_engine, _alembic_config, _UP, _schema)

    def get_columns(conn: Connection) -> dict[str, bool]:
        return {
            column["name"]: bool(column["nullable"])
            for column in sa.inspect(conn).get_columns(_TABLE)
        }

    assert await _run_async(_engine, get_columns) == {
        "id": False,
        "policy_id": True,
        "ran_at": False,
        "num_traces_deleted": False,
        "num_spans_deleted": False,
    }

    def get_indexed_columns(conn: Connection) -> list[list[Optional[str]]]:
        return [list(index["column_names"]) for index in sa.inspect(conn).get_indexes(_TABLE)]

    assert await _run_async(_engine, get_indexed_columns) == [["ran_at"]]

    def get_foreign_keys(conn: Connection) -> list[tuple[list[str], str, str]]:
        return [
            (
                list(foreign_key["constrained_columns"]),
                foreign_key["referred_table"],
                str(foreign_key.get("options", {}).get("ondelete", "")).upper(),
            )
            for foreign_key in sa.inspect(conn).get_foreign_keys(_TABLE)
        ]

    assert await _run_async(_engine, get_foreign_keys) == [
        (["policy_id"], "project_trace_retention_policies", "SET NULL")
    ]

    policy_id = await _run_async(_engine, _insert_policy)
    run_id = await _run_async(_engine, lambda conn: _insert_run(conn, policy_id))
    if _db_backend == "postgresql":
        # The test connection does not enforce SQLite foreign keys.
        await _run_async(_engine, lambda conn: _delete_policy(conn, policy_id))
        assert await _run_async(_engine, lambda conn: _get_run_policy_id(conn, run_id)) is None
    assert (
        await _run_async(_engine, lambda conn: _get_run_num_spans_deleted(conn, run_id))
        == _NUM_SPANS_PAST_INT32
    )

    await _down(_engine, _alembic_config, _DOWN, _schema)
    assert not await _run_async(_engine, lambda conn: sa.inspect(conn).has_table(_TABLE))

    await _up(_engine, _alembic_config, _UP, _schema)
    assert await _run_async(_engine, lambda conn: sa.inspect(conn).has_table(_TABLE))
    await _down(_engine, _alembic_config, _DOWN, _schema)


def _insert_policy(conn: Connection) -> int:
    policy_id = conn.execute(
        text(
            "INSERT INTO project_trace_retention_policies (name, cron_expression, rule) "
            """VALUES ('weekly', '0 0 * * 0', '{"type": "max_days", "max_days": 7}') """
            "RETURNING id"
        )
    ).scalar_one()
    conn.commit()
    assert isinstance(policy_id, int)
    return policy_id


def _insert_run(conn: Connection, policy_id: int) -> int:
    run_id = conn.execute(
        text(
            f"INSERT INTO {_TABLE} (policy_id, ran_at, num_traces_deleted, num_spans_deleted) "
            "VALUES (:policy_id, :ran_at, :num_traces_deleted, :num_spans_deleted) RETURNING id"
        ),
        {
            "policy_id": policy_id,
            "ran_at": datetime.now(timezone.utc),
            "num_traces_deleted": _NUM_SPANS_PAST_INT32 // 5,
            "num_spans_deleted": _NUM_SPANS_PAST_INT32,
        },
    ).scalar_one()
    conn.commit()
    assert isinstance(run_id, int)
    return run_id


def _delete_policy(conn: Connection, policy_id: int) -> None:
    conn.execute(
        text("DELETE FROM project_trace_retention_policies WHERE id = :id"), {"id": policy_id}
    )
    conn.commit()


def _get_run_policy_id(conn: Connection, run_id: int) -> object:
    return conn.execute(
        text(f"SELECT policy_id FROM {_TABLE} WHERE id = :id"), {"id": run_id}
    ).scalar_one()


def _get_run_num_spans_deleted(conn: Connection, run_id: int) -> object:
    return conn.execute(
        text(f"SELECT num_spans_deleted FROM {_TABLE} WHERE id = :id"), {"id": run_id}
    ).scalar_one()
