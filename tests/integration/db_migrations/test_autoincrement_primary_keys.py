"""Verify ID non-reuse at head and across historical migration boundaries.

Head checks cover the final schema's AUTOINCREMENT behavior. Migration checks
allocate and delete IDs before upgrading or downgrading: preserving the
AUTOINCREMENT declaration alone does not preserve SQLite's saved counter.
"""

from datetime import datetime, timedelta, timezone
from secrets import token_hex
from typing import Callable, Literal

import pytest
import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy.ext.asyncio import AsyncEngine

from phoenix.db import models
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import ModelProvider
from phoenix.db.types.prompts import (
    PromptChatTemplate,
    PromptOpenAIInvocationParameters,
    PromptOpenAIInvocationParametersContent,
)

from . import _down, _run_async, _up


def _create_user_role(connection: sa.Connection) -> int:
    role_id: int = connection.execute(
        sa.text("INSERT INTO user_roles (name) VALUES ('MEMBER') RETURNING id")
    ).scalar_one()
    assert isinstance(role_id, int)
    return role_id


def _insert_user(connection: sa.Connection, role_id: int) -> int:
    users = sa.Table("users", sa.MetaData(), autoload_with=connection)
    values: dict[str, object] = {
        "user_role_id": role_id,
        "username": token_hex(8),
        "email": f"{token_hex(8)}@example.com",
        "password_hash": b"hash",
        "password_salt": b"salt",
        "reset_password": False,
    }
    if "auth_method" in users.c:
        values["auth_method"] = "LOCAL"
    user_id: int = connection.execute(
        users.insert().values(**values).returning(users.c.id)
    ).scalar_one()
    assert isinstance(user_id, int)
    return user_id


def _insert_token(connection: sa.Connection, table_name: str, user_id: int) -> int:
    table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
    values: dict[str, object] = {
        "user_id": user_id,
        "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    if table_name == "api_keys":
        values["name"] = token_hex(8)
    elif table_name == "access_tokens":
        values["refresh_token_id"] = _insert_token(connection, "refresh_tokens", user_id)
    elif table_name == "password_reset_tokens":
        role_id: int = connection.execute(
            sa.text("SELECT user_role_id FROM users WHERE id = :user_id"),
            {"user_id": user_id},
        ).scalar_one()
        assert isinstance(role_id, int)
        values["user_id"] = _insert_user(connection, role_id)
    token_id: int = connection.execute(
        table.insert().values(**values).returning(table.c.id)
    ).scalar_one()
    assert isinstance(token_id, int)
    return token_id


def _assert_autoincrement_preserved(
    connection: sa.Connection,
    table_name: str,
    insert: Callable[[], int],
    previous_id: int = 0,
) -> None:
    table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
    new_id = insert()
    assert new_id > previous_id, f"{table_name}: {new_id=} must exceed {previous_id=}"
    connection.execute(table.delete().where(table.c.id == new_id))
    next_id = insert()
    assert next_id > new_id, f"{table_name}: {next_id=} must exceed deleted {new_id=}"


@pytest.mark.parametrize(
    "table_name",
    ["users", "password_reset_tokens", "refresh_tokens", "access_tokens", "api_keys"],
)
async def test_auth_tables_autoincrement_at_head(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _schema: str,
    table_name: str,
) -> None:
    await _up(_engine, _alembic_config, "head", _schema)

    def verify(connection: sa.Connection) -> None:
        role_id = _create_user_role(connection)
        user_id = _insert_user(connection, role_id) if table_name != "users" else 0
        _assert_autoincrement_preserved(
            connection,
            table_name,
            lambda: (
                _insert_user(connection, role_id)
                if table_name == "users"
                else _insert_token(connection, table_name, user_id)
            ),
        )
        connection.commit()

    await _run_async(_engine, verify)


async def test_prompt_versions_autoincrement_at_head(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _schema: str,
) -> None:
    await _up(_engine, _alembic_config, "head", _schema)

    def verify(connection: sa.Connection) -> None:
        prompt_id = connection.execute(
            sa.insert(models.Prompt)
            .values(name=Identifier.model_validate(token_hex(16)), metadata_={})
            .returning(models.Prompt.id)
        ).scalar_one()

        def insert() -> int:
            version_id = connection.execute(
                sa.insert(models.PromptVersion)
                .values(
                    prompt_id=prompt_id,
                    template=PromptChatTemplate(type="chat", messages=[]),
                    template_type="CHAT",
                    template_format="MUSTACHE",
                    model_provider=ModelProvider.OPENAI,
                    model_name=token_hex(16),
                    metadata_={},
                    invocation_parameters=PromptOpenAIInvocationParameters(
                        type="openai",
                        openai=PromptOpenAIInvocationParametersContent(temperature=0.5),
                    ),
                )
                .returning(models.PromptVersion.id)
            ).scalar_one()
            assert isinstance(version_id, int)
            return version_id

        _assert_autoincrement_preserved(connection, "prompt_versions", insert)
        connection.commit()

    await _run_async(_engine, verify)


async def test_projects_autoincrement_at_head(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _schema: str,
) -> None:
    await _up(_engine, _alembic_config, "head", _schema)

    def verify(connection: sa.Connection) -> None:
        def insert() -> int:
            project_id = connection.execute(
                sa.text("INSERT INTO projects (name) VALUES (:name) RETURNING id"),
                {"name": token_hex(8)},
            ).scalar_one()
            assert isinstance(project_id, int)
            return project_id

        _assert_autoincrement_preserved(connection, "projects", insert)
        connection.commit()

    await _run_async(_engine, verify)


@pytest.mark.parametrize("table_name", ["project_evaluators", "dataset_evaluators"])
async def test_evaluator_bindings_autoincrement_at_head(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _schema: str,
    table_name: str,
) -> None:
    await _up(_engine, _alembic_config, "head", _schema)

    def verify(connection: sa.Connection) -> None:
        target_project_id = connection.execute(
            sa.text("INSERT INTO projects (name) VALUES (:name) RETURNING id"),
            {"name": token_hex(8)},
        ).scalar_one()
        trace_project_id = connection.execute(
            sa.text("INSERT INTO projects (name) VALUES (:name) RETURNING id"),
            {"name": f"eval-trace-{token_hex(8)}"},
        ).scalar_one()
        dataset_id = connection.execute(
            sa.text("INSERT INTO datasets (name, metadata) VALUES (:name, '{}') RETURNING id"),
            {"name": token_hex(8)},
        ).scalar_one()
        evaluator_id = connection.execute(
            sa.text(
                "INSERT INTO evaluators (name, metadata, kind) "
                "VALUES (:name, '{}', 'BUILTIN') RETURNING id"
            ),
            {"name": token_hex(8)},
        ).scalar_one()
        connection.execute(
            sa.text(
                "INSERT INTO builtin_evaluators (id, key, input_schema, output_configs) "
                "VALUES (:id, :key, '{}', '[]')"
            ),
            {"id": evaluator_id, "key": token_hex(8)},
        )

        def insert() -> int:
            if table_name == "project_evaluators":
                binding_id = connection.execute(
                    sa.text(
                        "INSERT INTO project_evaluators "
                        "(project_id, evaluator_id, trace_project_id, name, sampling_rate, "
                        "evaluation_target, evaluation_delay_seconds) "
                        "VALUES (:project_id, :evaluator_id, :trace_project_id, :name, "
                        "1.0, 'SPAN', 0) RETURNING id"
                    ),
                    {
                        "project_id": target_project_id,
                        "evaluator_id": evaluator_id,
                        "trace_project_id": trace_project_id,
                        "name": token_hex(8),
                    },
                ).scalar_one()
            else:
                binding_id = connection.execute(
                    sa.text(
                        "INSERT INTO dataset_evaluators "
                        "(dataset_id, evaluator_id, name, input_mapping, project_id) "
                        "VALUES (:dataset_id, :evaluator_id, :name, "
                        '\'{"literal_mapping": {}, "path_mapping": {}}\', :project_id) '
                        "RETURNING id"
                    ),
                    {
                        "dataset_id": dataset_id,
                        "evaluator_id": evaluator_id,
                        "name": token_hex(8),
                        "project_id": trace_project_id,
                    },
                ).scalar_one()
            assert isinstance(binding_id, int)
            return binding_id

        _assert_autoincrement_preserved(connection, table_name, insert)
        connection.commit()

    await _run_async(_engine, verify)


def _insert_returning_id(
    connection: sa.Connection,
    statement: str,
    parameters: dict[str, object] | None = None,
) -> int:
    inserted_id = connection.execute(sa.text(statement), parameters or {}).scalar_one()
    assert isinstance(inserted_id, int)
    return inserted_id


def _insert_project(connection: sa.Connection) -> int:
    return _insert_returning_id(
        connection,
        "INSERT INTO projects (name) VALUES (:name) RETURNING id",
        {"name": token_hex(8)},
    )


def _insert_span(connection: sa.Connection, project_id: int) -> int:
    trace_rowid = _insert_trace(connection, project_id)
    now = datetime.now(timezone.utc)
    return _insert_returning_id(
        connection,
        "INSERT INTO spans (trace_rowid, span_id, name, span_kind, start_time, end_time, "
        "attributes, events, status_code, status_message, cumulative_error_count, "
        "cumulative_llm_token_count_prompt, cumulative_llm_token_count_completion) "
        "VALUES (:trace_rowid, :span_id, :name, 'CHAIN', :now, :now, '{}', '[]', 'OK', '', "
        "0, 0, 0) RETURNING id",
        {"trace_rowid": trace_rowid, "span_id": token_hex(8), "name": token_hex(8), "now": now},
    )


def _insert_trace(connection: sa.Connection, project_id: int) -> int:
    now = datetime.now(timezone.utc)
    return _insert_returning_id(
        connection,
        "INSERT INTO traces (project_rowid, trace_id, start_time, end_time) "
        "VALUES (:project_id, :trace_id, :now, :now) RETURNING id",
        {"project_id": project_id, "trace_id": token_hex(16), "now": now},
    )


def _insert_project_session(connection: sa.Connection, project_id: int) -> int:
    now = datetime.now(timezone.utc)
    return _insert_returning_id(
        connection,
        "INSERT INTO project_sessions (session_id, project_id, start_time, end_time) "
        "VALUES (:session_id, :project_id, :now, :now) RETURNING id",
        {"session_id": token_hex(8), "project_id": project_id, "now": now},
    )


def _insert_project_evaluator(connection: sa.Connection, project_id: int) -> int:
    trace_project_id = _insert_project(connection)
    evaluator_id = _insert_returning_id(
        connection,
        "INSERT INTO evaluators (name, metadata, kind) "
        "VALUES (:name, '{}', 'BUILTIN') RETURNING id",
        {"name": token_hex(8)},
    )
    connection.execute(
        sa.text(
            "INSERT INTO builtin_evaluators (id, key, input_schema, output_configs) "
            "VALUES (:id, :key, '{}', '[]')"
        ),
        {"id": evaluator_id, "key": token_hex(8)},
    )
    return _insert_returning_id(
        connection,
        "INSERT INTO project_evaluators "
        "(project_id, evaluator_id, trace_project_id, name, sampling_rate, "
        "evaluation_target, evaluation_delay_seconds) "
        "VALUES (:project_id, :evaluator_id, :trace_project_id, :name, 1.0, 'SPAN', 0) "
        "RETURNING id",
        {
            "project_id": project_id,
            "evaluator_id": evaluator_id,
            "trace_project_id": trace_project_id,
            "name": token_hex(8),
        },
    )


def _insert_decision(connection: sa.Connection) -> int:
    return _insert_returning_id(
        connection,
        "INSERT INTO decisions (name, metadata) VALUES (:name, '{}') RETURNING id",
        {"name": token_hex(8)},
    )


def _insert_decision_version(connection: sa.Connection, decision_id: int) -> int:
    return _insert_returning_id(
        connection,
        "INSERT INTO decision_versions (decision_id, template_format, state, questions, "
        "model_provider, model_name, metadata) "
        "VALUES (:decision_id, 'NONE', '{}', '[]', 'OPENAI', :model_name, '{}') RETURNING id",
        {"decision_id": decision_id, "model_name": token_hex(8)},
    )


def _eval_work_unit_inserter(connection: sa.Connection, table_name: str) -> Callable[[], int]:
    project_id = _insert_project(connection)
    project_evaluator_id = _insert_project_evaluator(connection, project_id)

    def insert_parent() -> int:
        if table_name == "eval_work_units":
            return _insert_span(connection, project_id)
        if table_name == "eval_trace_work_units":
            return _insert_trace(connection, project_id)
        return _insert_project_session(connection, project_id)

    parent_column = {
        "eval_work_units": "span_rowid",
        "eval_trace_work_units": "trace_rowid",
        "eval_session_work_units": "project_session_rowid",
    }[table_name]
    has_decided_through = table_name != "eval_work_units"

    def insert() -> int:
        # A (parent, evaluator) pair is unique, so each insert needs its own parent row.
        columns = f"{parent_column}, project_evaluator_id"
        values = ":parent_id, :project_evaluator_id"
        parameters: dict[str, object] = {
            "parent_id": insert_parent(),
            "project_evaluator_id": project_evaluator_id,
        }
        if has_decided_through:
            columns += ", decided_through"
            values += ", :decided_through"
            parameters["decided_through"] = datetime.now(timezone.utc)
        return _insert_returning_id(
            connection,
            f"INSERT INTO {table_name} ({columns}) VALUES ({values}) RETURNING id",
            parameters,
        )

    return insert


def _decision_table_inserter(connection: sa.Connection, table_name: str) -> Callable[[], int]:
    if table_name == "decisions":
        return lambda: _insert_decision(connection)
    if table_name == "decision_labels":
        return lambda: _insert_returning_id(
            connection,
            "INSERT INTO decision_labels (name) VALUES (:name) RETURNING id",
            {"name": token_hex(8)},
        )
    decision_id = _insert_decision(connection)
    if table_name == "decision_versions":
        return lambda: _insert_decision_version(connection, decision_id)
    decision_version_id = _insert_decision_version(connection, decision_id)
    return lambda: _insert_returning_id(
        connection,
        "INSERT INTO decision_version_tags (name, decision_id, decision_version_id) "
        "VALUES (:name, :decision_id, :decision_version_id) RETURNING id",
        {
            "name": token_hex(8),
            "decision_id": decision_id,
            "decision_version_id": decision_version_id,
        },
    )


@pytest.mark.parametrize(
    "table_name",
    ["eval_work_units", "eval_trace_work_units", "eval_session_work_units", "eval_work_leases"],
)
async def test_online_eval_tables_autoincrement_at_head(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _schema: str,
    table_name: str,
) -> None:
    await _up(_engine, _alembic_config, "head", _schema)

    def verify(connection: sa.Connection) -> None:
        if table_name == "eval_work_leases":

            def insert() -> int:
                return _insert_returning_id(
                    connection,
                    "INSERT INTO eval_work_leases (name) VALUES (:name) RETURNING id",
                    {"name": token_hex(8)},
                )
        else:
            insert = _eval_work_unit_inserter(connection, table_name)
        _assert_autoincrement_preserved(connection, table_name, insert)
        connection.commit()

    await _run_async(_engine, verify)


@pytest.mark.parametrize(
    "table_name",
    ["decisions", "decision_versions", "decision_version_tags", "decision_labels"],
)
async def test_decision_tables_autoincrement_at_head(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _schema: str,
    table_name: str,
) -> None:
    await _up(_engine, _alembic_config, "head", _schema)

    def verify(connection: sa.Connection) -> None:
        insert = _decision_table_inserter(connection, table_name)
        _assert_autoincrement_preserved(connection, table_name, insert)
        connection.commit()

    await _run_async(_engine, verify)


@pytest.mark.parametrize(
    "revision,down_revision,table_name",
    [
        ("6a88424799fe", "8a3764fe7f1a", "users"),
        ("a1b2c3d4e5f6", "3f53d82a1b7e", "users"),
        ("132d988c5bef", "eaf1907ae453", "refresh_tokens"),
        ("132d988c5bef", "eaf1907ae453", "access_tokens"),
        ("132d988c5bef", "eaf1907ae453", "api_keys"),
        ("52e79887a7e3", "45c1d8813138", "api_keys"),
        ("52e79887a7e3", "45c1d8813138", "password_reset_tokens"),
        ("ac59da3e4035", "52e79887a7e3", "api_keys"),
        ("ac59da3e4035", "52e79887a7e3", "access_tokens"),
        ("ac59da3e4035", "52e79887a7e3", "refresh_tokens"),
        ("ac59da3e4035", "52e79887a7e3", "password_reset_tokens"),
    ],
)
@pytest.mark.parametrize("direction", ["upgrade", "downgrade"])
@pytest.mark.parametrize("rows", ["unused", "deleted_highest", "deleted_all"])
async def test_autoincrement_across_migration(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _schema: str,
    revision: str,
    down_revision: str,
    table_name: str,
    direction: Literal["upgrade", "downgrade"],
    rows: Literal["unused", "deleted_highest", "deleted_all"],
) -> None:
    await _up(
        _engine,
        _alembic_config,
        down_revision if direction == "upgrade" else revision,
        _schema,
    )

    def seed(connection: sa.Connection) -> tuple[int, int, int, list[int]]:
        role_id = _create_user_role(connection)
        user_id = _insert_user(connection, role_id) if table_name != "users" else 0
        previous_id = 0
        surviving_ids = []
        if rows != "unused":
            for _ in range(3):
                previous_id = (
                    _insert_user(connection, role_id)
                    if table_name == "users"
                    else _insert_token(connection, table_name, user_id)
                )
                surviving_ids.append(previous_id)
            table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
            if rows == "deleted_all":
                connection.execute(table.delete())
                surviving_ids.clear()
            else:
                connection.execute(table.delete().where(table.c.id == previous_id))
                surviving_ids.pop()
        connection.commit()
        return role_id, user_id, previous_id, surviving_ids

    role_id, user_id, previous_id, surviving_ids = await _run_async(_engine, seed)
    if direction == "upgrade":
        await _up(_engine, _alembic_config, revision, _schema)
    else:
        await _down(_engine, _alembic_config, down_revision, _schema)

    def verify(connection: sa.Connection) -> None:
        table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
        assert list(connection.scalars(sa.select(table.c.id).order_by(table.c.id))) == surviving_ids
        _assert_autoincrement_preserved(
            connection,
            table_name,
            lambda: (
                _insert_user(connection, role_id)
                if table_name == "users"
                else _insert_token(connection, table_name, user_id)
            ),
            previous_id,
        )
        connection.commit()

    await _run_async(_engine, verify)
