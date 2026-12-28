from typing import Optional

import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import AsyncEngine
from typing_extensions import assert_never

from . import (
    _DBBackend,
    _down,
    _get_table_schema_info,
    _run_async,
    _TableSchemaInfo,
    _up,
    _verify_clean_state,
)

_DOWN = "0ac7174be711"
_UP = "844bf234cccf"

_TABLE_NAMES = (
    "destinations",
    "destination_event_types",
    "event_log",
    "deliveries",
    "delivery_attempts",
)


def _get_expected_schema_infos(db_backend: _DBBackend) -> dict[str, _TableSchemaInfo]:
    if db_backend == "postgresql":
        backend_index_names = {
            "destinations": {"pk_destinations", "uq_destinations_name"},
            "destination_event_types": {
                "pk_destination_event_types",
                "uq_destination_event_types_destination_id_event_type",
            },
            "event_log": {"pk_event_log", "uq_event_log_event_id"},
            "deliveries": {"pk_deliveries", "uq_deliveries_event_log_id_destination_id"},
            "delivery_attempts": {"pk_delivery_attempts"},
        }
    elif db_backend == "sqlite":
        backend_index_names = {
            table_name: {f"sqlite_autoindex_{table_name}_1"} for table_name in _TABLE_NAMES
        }
    else:
        assert_never(db_backend)
    return {
        "destinations": _TableSchemaInfo(
            table_name="destinations",
            column_names=frozenset(
                {
                    "id",
                    "name",
                    "type",
                    "enabled",
                    "config",
                    "user_id",
                    "created_at",
                    "updated_at",
                }
            ),
            index_names=frozenset(
                {"ix_destinations_user_id", *backend_index_names["destinations"]}
            ),
            constraint_names=frozenset(
                {
                    "pk_destinations",
                    "uq_destinations_name",
                    "fk_destinations_user_id_users",
                }
            ),
            nullable_column_names=frozenset({"user_id"}),
        ),
        "destination_event_types": _TableSchemaInfo(
            table_name="destination_event_types",
            column_names=frozenset({"id", "destination_id", "event_type"}),
            index_names=frozenset(
                {
                    "ix_destination_event_types_event_type",
                    *backend_index_names["destination_event_types"],
                }
            ),
            constraint_names=frozenset(
                {
                    "pk_destination_event_types",
                    "uq_destination_event_types_destination_id_event_type",
                    "fk_destination_event_types_destination_id_destinations",
                }
            ),
            nullable_column_names=frozenset(),
        ),
        "event_log": _TableSchemaInfo(
            table_name="event_log",
            column_names=frozenset({"id", "event_id", "type", "payload", "created_at"}),
            index_names=frozenset(backend_index_names["event_log"]),
            constraint_names=frozenset(
                {
                    "pk_event_log",
                    "uq_event_log_event_id",
                    "ck_event_log_`valid_event_id`",
                }
            ),
            nullable_column_names=frozenset(),
        ),
        "deliveries": _TableSchemaInfo(
            table_name="deliveries",
            column_names=frozenset(
                {
                    "id",
                    "event_log_id",
                    "destination_id",
                    "status",
                    "num_attempts",
                    "next_attempt_at",
                    "created_at",
                }
            ),
            index_names=frozenset(
                {
                    "ix_deliveries_destination_id",
                    "ix_deliveries_pending_next_attempt_at",
                    *backend_index_names["deliveries"],
                }
            ),
            constraint_names=frozenset(
                {
                    "pk_deliveries",
                    "uq_deliveries_event_log_id_destination_id",
                    "fk_deliveries_event_log_id_event_log",
                    "fk_deliveries_destination_id_destinations",
                    "ck_deliveries_`valid_status`",
                }
            ),
            nullable_column_names=frozenset(),
        ),
        "delivery_attempts": _TableSchemaInfo(
            table_name="delivery_attempts",
            column_names=frozenset(
                {
                    "id",
                    "delivery_id",
                    "started_at",
                    "duration_ms",
                    "status_code",
                    "error_type",
                }
            ),
            index_names=frozenset(
                {"ix_delivery_attempts_delivery_id", *backend_index_names["delivery_attempts"]}
            ),
            constraint_names=frozenset(
                {
                    "pk_delivery_attempts",
                    "fk_delivery_attempts_delivery_id_deliveries",
                    "ck_delivery_attempts_`valid_error_type`",
                }
            ),
            nullable_column_names=frozenset({"status_code", "error_type"}),
        ),
    }


def _get_pending_index_definition(conn: Connection, db_backend: _DBBackend, schema: str) -> str:
    if db_backend == "postgresql":
        definition = conn.execute(
            sa.text(
                "SELECT indexdef FROM pg_indexes "
                "WHERE schemaname = :schema AND indexname = 'ix_deliveries_pending_next_attempt_at'"
            ),
            {"schema": schema},
        ).scalar_one()
    elif db_backend == "sqlite":
        definition = conn.execute(
            sa.text(
                "SELECT sql FROM sqlite_master "
                "WHERE type = 'index' AND name = 'ix_deliveries_pending_next_attempt_at'"
            )
        ).scalar_one()
    else:
        assert_never(db_backend)
    assert isinstance(definition, str)
    return definition


async def test_webhook_tables_schema(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: _DBBackend,
    _schema: str,
) -> None:
    await _verify_clean_state(_engine, _schema)

    def get_schema_infos(conn: Connection) -> dict[str, Optional[_TableSchemaInfo]]:
        return {
            table_name: _get_table_schema_info(conn, table_name, _db_backend, _schema)
            for table_name in _TABLE_NAMES
        }

    await _up(_engine, _alembic_config, _DOWN, _schema)
    assert await _run_async(_engine, get_schema_infos) == dict.fromkeys(_TABLE_NAMES)

    await _up(_engine, _alembic_config, _UP, _schema)
    assert await _run_async(_engine, get_schema_infos) == _get_expected_schema_infos(_db_backend)
    pending_index_definition = await _run_async(
        _engine, lambda conn: _get_pending_index_definition(conn, _db_backend, _schema)
    )
    if _db_backend == "postgresql":
        assert pending_index_definition.endswith(
            "(next_attempt_at) WHERE ((status)::text = 'pending'::text)"
        )
    elif _db_backend == "sqlite":
        assert pending_index_definition.endswith("(next_attempt_at) WHERE status = 'pending'")
    else:
        assert_never(_db_backend)

    await _down(_engine, _alembic_config, _DOWN, _schema)
    assert await _run_async(_engine, get_schema_infos) == dict.fromkeys(_TABLE_NAMES)
