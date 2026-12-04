"""Migration test for da8fecac5cb7 (custom provider ids are never reused)."""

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


def _count_rows_by_referencing_table(conn: Connection) -> dict[str, int]:
    return {
        table_name: conn.execute(text(f"SELECT count(*) FROM {table_name}")).scalar_one()
        for table_name in sorted(_referencing_tables(conn))
    }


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
    rows_before = await _run_async(_engine, _count_rows_by_referencing_table)
    assert {
        "agent_sessions",
        "custom_provider_model_types",
        "prompt_versions",
    } <= set(rows_before)

    await _up(_engine, _alembic_config, _UP, _schema)

    def verify_upgrade(conn: Connection) -> int:
        assert _is_autoincrement(conn)
        assert _count_rows_by_referencing_table(conn) == rows_before
        rows = conn.execute(
            text(f"SELECT id, name, provider, sdk, config FROM {_TABLE} ORDER BY id")
        ).all()
        assert [(r.id, r.name, bytes(r.config)) for r in rows] == [
            (seeded["keep_id"], "keep", b"encrypted-keep"),
            (seeded["drop_id"], "drop-newest", b"encrypted-drop-newest"),
        ]
        for table_name, column, row_id in (
            ("prompt_versions", "id", seeded["prompt_version_id"]),
            ("agent_sessions", "id", seeded["agent_session_id"]),
        ):
            referenced = conn.execute(
                text(f"SELECT custom_provider_id FROM {table_name} WHERE {column} = :id"),
                {"id": row_id},
            ).scalar_one()
            assert referenced == seeded["keep_id"]
        assert (
            conn.execute(text("SELECT provider_id FROM custom_provider_model_types")).scalar_one()
            == seeded["keep_id"]
        )
        assert (
            conn.execute(
                text("SELECT provider_id FROM custom_provider_model_profiles")
            ).scalar_one()
            == seeded["keep_id"]
        )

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
        assert _count_rows_by_referencing_table(conn) == rows_before
        ids = list(conn.scalars(text(f"SELECT id FROM {_TABLE} ORDER BY id")))
        assert ids == [seeded["keep_id"], new_id]

    await _run_async(_engine, verify_downgrade)
