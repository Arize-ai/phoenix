import json
from typing import Any, Optional

from alembic.config import Config
from sqlalchemy import Connection, Dialect, text
from sqlalchemy.ext.asyncio import AsyncEngine

from phoenix.db.models import _AnnotationConfigList

from . import _run_async, _up

_DOWN = "e724eb2ee5cf"
_UP = "b4c8e2a91d37"

_FREEFORM_CONFIG = {"type": "FREEFORM", "name": "needs_review"}
_EXISTING_CONFIGS = [
    {
        "type": "CATEGORICAL",
        "name": "exact_match",
        "optimization_direction": "MAXIMIZE",
        "values": [{"label": "match", "score": 1.0}, {"label": "mismatch", "score": 0.0}],
    }
]


def _insert_evaluator(conn: Connection, *, name: str, kind: str, configs: Optional[str]) -> int:
    evaluator_id = conn.execute(
        text(
            "INSERT INTO evaluators (name, metadata, kind) VALUES (:name, :metadata, :kind) "
            "RETURNING id"
        ),
        {"name": name, "metadata": "{}", "kind": kind},
    ).scalar_one()
    table = {"CODE": "code_evaluators", "BUILTIN": "builtin_evaluators"}[kind]
    if kind == "CODE":
        conn.execute(
            text(f"INSERT INTO {table} (id, language, output_configs) VALUES (:id, 'PYTHON', :c)"),
            {"id": evaluator_id, "c": configs},
        )
    else:
        conn.execute(
            text(
                f"INSERT INTO {table} (id, key, input_schema, output_configs) "
                "VALUES (:id, :name, :schema, :c)"
            ),
            {"id": evaluator_id, "name": name, "schema": "{}", "c": configs},
        )
    return int(evaluator_id)


def _stored_configs(conn: Connection, *, table: str, evaluator_id: int) -> Any:
    value = conn.execute(
        text(f"SELECT output_configs FROM {table} WHERE id = :id"), {"id": evaluator_id}
    ).scalar_one()
    return json.loads(value) if isinstance(value, str) else value


async def test_empty_code_evaluator_output_configs_become_one_freeform_config(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _schema: str,
) -> None:
    await _up(_engine, _alembic_config, _DOWN, _schema)

    def _seed(conn: Connection) -> tuple[int, int, int]:
        seeded = (
            _insert_evaluator(conn, name="needs_review", kind="CODE", configs="[]"),
            _insert_evaluator(
                conn, name="exact_match", kind="CODE", configs=json.dumps(_EXISTING_CONFIGS)
            ),
            _insert_evaluator(conn, name="contains", kind="BUILTIN", configs="[]"),
        )
        conn.commit()
        return seeded

    empty_code, code_with_configs, builtin = await _run_async(_engine, _seed)
    await _up(_engine, _alembic_config, _UP, _schema)

    def _verify(conn: Connection) -> None:
        stored = _stored_configs(conn, table="code_evaluators", evaluator_id=empty_code)
        assert stored == [_FREEFORM_CONFIG]
        # The column's own type reads the migrated value back as a free-form config.
        loaded = _AnnotationConfigList().process_result_value(stored, Dialect())
        assert loaded is not None and len(loaded) == 1
        assert loaded[0].type == "FREEFORM" and loaded[0].name == "needs_review"
        assert (
            _stored_configs(conn, table="code_evaluators", evaluator_id=code_with_configs)
            == _EXISTING_CONFIGS
        )
        # Built-in evaluators are not code evaluators, so an empty list there is left alone.
        assert _stored_configs(conn, table="builtin_evaluators", evaluator_id=builtin) == []

    await _run_async(_engine, _verify)
