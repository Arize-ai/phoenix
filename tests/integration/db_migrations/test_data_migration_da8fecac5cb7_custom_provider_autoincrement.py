"""Migration test for da8fecac5cb7 (custom provider ids are never reused)."""

from datetime import datetime, timezone

import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import AsyncEngine

from . import _down, _run_async, _up

_DOWN = "e724eb2ee5cf"
_UP = "da8fecac5cb7"
_TABLE = "generative_model_custom_providers"


def _insert(conn: Connection, sql: str, **params: object) -> int:
    row_id = conn.execute(text(sql + " RETURNING id"), params).scalar_one()
    assert isinstance(row_id, int)
    return row_id


def _insert_provider(conn: Connection, name: str) -> int:
    return _insert(
        conn,
        f"INSERT INTO {_TABLE} (name, provider, sdk, config) "
        "VALUES (:name, 'openai', 'openai', :config)",
        name=name,
        config=b"encrypted-" + name.encode(),
    )


def _referencing_tables(conn: Connection) -> set[str]:
    inspector = sa.inspect(conn)
    return {
        table_name
        for table_name in inspector.get_table_names()
        if any(
            foreign_key["referred_table"] == _TABLE
            for foreign_key in inspector.get_foreign_keys(table_name)
        )
    }


def _snapshot_references(conn: Connection) -> dict[tuple[str, str], list[tuple[object, ...]]]:
    """Map each (table, foreign key column) to its rows' primary keys and referenced ids."""
    inspector = sa.inspect(conn)
    snapshot: dict[tuple[str, str], list[tuple[object, ...]]] = {}
    for table_name in sorted(_referencing_tables(conn)):
        key_columns = inspector.get_pk_constraint(table_name)["constrained_columns"]
        for foreign_key in inspector.get_foreign_keys(table_name):
            if foreign_key["referred_table"] != _TABLE:
                continue
            for column in foreign_key["constrained_columns"]:
                selected = ", ".join([*key_columns, column])
                rows = conn.execute(
                    text(f"SELECT {selected} FROM {table_name} ORDER BY {', '.join(key_columns)}")
                ).all()
                snapshot[(table_name, column)] = [tuple(row) for row in rows]
    return snapshot


def _seed_experiment_tasks(conn: Connection, *, provider_id: int, decision_version_id: int) -> None:
    now = datetime.now(timezone.utc)
    dataset_id = _insert(
        conn,
        "INSERT INTO datasets (name, description, metadata, created_at, updated_at) "
        "VALUES ('d', NULL, '{}', :now, :now)",
        now=now,
    )
    dataset_version_id = _insert(
        conn,
        "INSERT INTO dataset_versions (dataset_id, description, metadata, created_at) "
        "VALUES (:dataset_id, NULL, '{}', :now)",
        dataset_id=dataset_id,
        now=now,
    )
    for job_type in ("PROMPT", "DECISION"):
        experiment_id = _insert(
            conn,
            "INSERT INTO experiments "
            "(dataset_id, dataset_version_id, name, repetitions, metadata, created_at, "
            "updated_at) VALUES (:dataset_id, :dataset_version_id, :name, 1, '{}', :now, :now)",
            dataset_id=dataset_id,
            dataset_version_id=dataset_version_id,
            name=f"experiment-{job_type}",
            now=now,
        )
        conn.execute(
            text("INSERT INTO experiment_jobs (id, type) VALUES (:id, :type)"),
            {"id": experiment_id, "type": job_type},
        )
        if job_type == "PROMPT":
            conn.execute(
                text(
                    "INSERT INTO experiment_prompt_tasks (id, type, model_provider, model_name, "
                    "custom_provider_id, template_type, template_format, template) "
                    "VALUES (:id, 'PROMPT', 'OPENAI', 'm', :provider_id, 'CHAT', 'MUSTACHE', "
                    '\'{"type": "chat", "messages": []}\')'
                ),
                {"id": experiment_id, "provider_id": provider_id},
            )
        else:
            conn.execute(
                text(
                    "INSERT INTO experiment_decision_tasks (id, type, model_provider, "
                    "model_name, custom_provider_id, config, decision_version_id) "
                    "VALUES (:id, 'DECISION', 'OPENAI', 'm', :provider_id, '{}', "
                    ":decision_version_id)"
                ),
                {
                    "id": experiment_id,
                    "provider_id": provider_id,
                    "decision_version_id": decision_version_id,
                },
            )


def _seed(conn: Connection) -> dict[str, int]:
    conn.execute(text("INSERT INTO user_roles (name) VALUES ('MEMBER')"))
    keep_id = _insert_provider(conn, "keep")
    drop_id = _insert_provider(conn, "drop-newest")
    user_id = _insert(
        conn,
        "INSERT INTO users (user_role_id, username, email, password_hash, password_salt, "
        "reset_password, auth_method) "
        "VALUES ((SELECT id FROM user_roles WHERE name = 'MEMBER'), 'u', 'u@example.com', "
        "'h', 's', false, 'LOCAL')",
    )
    prompt_id = _insert(conn, "INSERT INTO prompts (name, metadata) VALUES ('p', '{}')")
    prompt_version_id = _insert(
        conn,
        "INSERT INTO prompt_versions (prompt_id, template_type, template_format, template, "
        "invocation_parameters, model_provider, model_name, metadata, custom_provider_id) "
        "VALUES (:prompt_id, 'CHAT', 'MUSTACHE', "
        '\'{"type": "chat", "messages": []}\', \'{"type": "openai", "openai": {}}\', '
        "'OPENAI', 'm', '{}', :provider_id)",
        prompt_id=prompt_id,
        provider_id=keep_id,
    )
    conn.execute(
        text(
            "INSERT INTO custom_provider_model_types (provider_id, model_type) "
            "VALUES (:provider_id, 'CHAT')"
        ),
        {"provider_id": keep_id},
    )
    profile_id = _insert(
        conn, "INSERT INTO model_profiles (model_type, name) VALUES ('CHAT', 'gpt')"
    )
    conn.execute(
        text(
            "INSERT INTO custom_provider_model_profiles "
            "(provider_id, model_type, model_profile_id, position) "
            "VALUES (:provider_id, 'CHAT', :profile_id, 0)"
        ),
        {"provider_id": keep_id, "profile_id": profile_id},
    )
    agent_session_id = _insert(
        conn,
        "INSERT INTO agent_sessions (project_name, user_id, title, model_provider, model_name, "
        "custom_provider_id, is_ephemeral) "
        "VALUES ('pxi', :user_id, 't', 'OPENAI', 'm', :provider_id, false)",
        user_id=user_id,
        provider_id=keep_id,
    )
    now = datetime.now(timezone.utc)
    decision_id = _insert(
        conn,
        "INSERT INTO decisions (name, metadata, created_at, updated_at) "
        "VALUES ('triage', '{}', :now, :now)",
        now=now,
    )
    decision_version_id = _insert(
        conn,
        "INSERT INTO decision_versions (decision_id, template_format, state, questions, "
        "model_provider, model_name, custom_provider_id, metadata, created_at) "
        "VALUES (:decision_id, 'MUSTACHE', "
        "'{\"type\": \"json\", \"template\": \"{{state}}\"}', '[]', 'OPENAI', 'm', "
        ":provider_id, '{}', :now)",
        decision_id=decision_id,
        provider_id=keep_id,
        now=now,
    )
    _seed_experiment_tasks(conn, provider_id=keep_id, decision_version_id=decision_version_id)
    conn.commit()
    return {
        "keep_id": keep_id,
        "drop_id": drop_id,
        "prompt_version_id": prompt_version_id,
        "agent_session_id": agent_session_id,
    }


def _is_autoincrement(conn: Connection) -> bool:
    if conn.dialect.name != "sqlite":
        return True
    ddl = conn.execute(
        text("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = :name"),
        {"name": _TABLE},
    ).scalar_one()
    return "AUTOINCREMENT" in ddl.upper()


async def test_da8fecac5cb7_preserves_rows_and_references_and_stops_id_reuse(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _schema: str,
) -> None:
    await _up(_engine, _alembic_config, _DOWN, _schema)
    seeded = await _run_async(_engine, _seed)
    references_before = await _run_async(_engine, _snapshot_references)
    assert {
        "agent_sessions",
        "custom_provider_model_types",
        "decision_versions",
        "experiment_decision_tasks",
        "experiment_prompt_tasks",
        "prompt_versions",
    } <= {table_name for table_name, _ in references_before}
    for rows in references_before.values():
        assert rows, "every referencing table is seeded"
        assert {row[-1] for row in rows} == {seeded["keep_id"]}

    await _up(_engine, _alembic_config, _UP, _schema)

    def verify_upgrade(conn: Connection) -> int:
        assert _is_autoincrement(conn)
        assert _snapshot_references(conn) == references_before
        rows = conn.execute(
            text(f"SELECT id, name, provider, sdk, config FROM {_TABLE} ORDER BY id")
        ).all()
        assert [(r.id, r.name, r.provider, r.sdk, bytes(r.config)) for r in rows] == [
            (seeded["keep_id"], "keep", "openai", "openai", b"encrypted-keep"),
            (seeded["drop_id"], "drop-newest", "openai", "openai", b"encrypted-drop-newest"),
        ]

        conn.execute(text(f"DELETE FROM {_TABLE} WHERE id = :id"), {"id": seeded["drop_id"]})
        new_id = _insert_provider(conn, "replacement")
        conn.commit()
        return new_id

    new_id = await _run_async(_engine, verify_upgrade)
    assert new_id > seeded["drop_id"], "the id of a deleted provider must not be reused"

    await _down(_engine, _alembic_config, _DOWN, _schema)

    def verify_downgrade(conn: Connection) -> None:
        if conn.dialect.name == "sqlite":
            assert not _is_autoincrement(conn)
        assert _snapshot_references(conn) == references_before
        ids = list(conn.scalars(text(f"SELECT id FROM {_TABLE} ORDER BY id")))
        assert ids == [seeded["keep_id"], new_id]

    await _run_async(_engine, verify_downgrade)
