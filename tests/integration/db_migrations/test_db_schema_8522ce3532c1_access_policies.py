"""
Schema test for the access policy tables.

An access policy grants a permission set on projects to everyone, a user, a group or a
role. It narrows to one project or to projects matching an attribute filter, which is
either fixed (resource attribute equals a value) or dynamic (resource attribute compared
with an attribute of the requesting user or their groups). CHECK constraints admit only
these shapes, and a unique index over COALESCEd columns rejects duplicate grants despite
their nullable columns.
"""

from secrets import token_hex
from typing import Any, Literal

import pytest
import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import AsyncEngine

from . import _down, _run_async, _up, _verify_clean_state

_DOWN = "0ac7174be711"
_UP = "8522ce3532c1"

_NEW_TABLES = (
    "access_policies",
    "resource_attributes",
    "permission_set_items",
    "permission_sets",
    "user_attributes",
    "user_group_attributes",
    "user_group_memberships",
    "user_groups",
)


def _insert(connection: Connection, table_name: str, values: dict[str, Any]) -> Any:
    table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
    statement = table.insert().values(**values)
    row_id = None
    if "id" in table.c:
        row_id = connection.execute(statement.returning(table.c.id)).scalar_one()
    else:
        connection.execute(statement)
    connection.commit()
    return row_id


def _insert_fixtures(connection: Connection) -> dict[str, int]:
    role_id = connection.execute(
        sa.text("INSERT INTO user_roles (name) VALUES ('MEMBER') RETURNING id")
    ).scalar_one()
    user_id = _insert(
        connection,
        "users",
        {
            "user_role_id": role_id,
            "username": token_hex(8),
            "email": f"{token_hex(8)}@example.com",
            "password_hash": b"hash",
            "password_salt": b"salt",
            "reset_password": False,
            "auth_method": "LOCAL",
        },
    )
    project_id = _insert(connection, "projects", {"name": token_hex(8)})
    group_id = _insert(
        connection, "user_groups", {"provider": "oauth2:google", "group_key": "search"}
    )
    viewer_id, editor_id = (
        connection.execute(
            sa.text("SELECT id FROM permission_sets WHERE name = :name"), {"name": name}
        ).scalar_one()
        for name in ("Resource Viewer", "Resource Editor")
    )
    return {
        "role_id": role_id,
        "user_id": user_id,
        "project_id": project_id,
        "group_id": group_id,
        "viewer_id": viewer_id,
        "editor_id": editor_id,
    }


def _list_permission_sets(connection: Connection) -> dict[str, set[str]]:
    rows = connection.execute(
        sa.text(
            "SELECT permission_sets.name, permission_set_items.permission "
            "FROM permission_sets JOIN permission_set_items "
            "ON permission_set_items.permission_set_id = permission_sets.id "
            "WHERE permission_sets.is_built_in"
        )
    ).all()
    permission_sets: dict[str, set[str]] = {}
    for name, permission in rows:
        permission_sets.setdefault(name, set()).add(permission)
    return permission_sets


def _list_table_names(connection: Connection) -> set[str]:
    return set(sa.inspect(connection).get_table_names())


async def test_access_policies_schema(
    _engine: AsyncEngine,
    _alembic_config: Config,
    _db_backend: Literal["sqlite", "postgresql"],
    _schema: str,
) -> None:
    await _verify_clean_state(_engine, _schema)
    await _up(_engine, _alembic_config, _DOWN, _schema)
    await _up(_engine, _alembic_config, _UP, _schema)

    assert await _run_async(_engine, _list_permission_sets) == {
        "Resource Viewer": {"read"},
        "Resource Editor": {"read", "write"},
    }
    ids = await _run_async(_engine, _insert_fixtures)

    async def insert(table_name: str, values: dict[str, Any]) -> Any:
        return await _run_async(_engine, lambda conn: _insert(conn, table_name, values))

    async def assert_rejected(table_name: str, values: dict[str, Any], match: str) -> None:
        with pytest.raises(Exception, match=match):
            await insert(table_name, values)

    # Permission sets: built-in names are reserved, and permissions are an enum.
    await assert_rejected(
        "permission_sets", {"name": "Resource Viewer", "is_built_in": False}, "built_in_names"
    )
    await assert_rejected(
        "permission_sets", {"name": "Access Manager", "is_built_in": True}, "built_in_names"
    )
    await assert_rejected("permission_sets", {"name": " ", "is_built_in": False}, "valid_name")
    access_manager_id = await insert(
        "permission_sets", {"name": "Access Manager", "is_built_in": False}
    )
    await insert(
        "permission_set_items",
        {"permission_set_id": access_manager_id, "permission": "manage_access"},
    )
    await assert_rejected(
        "permission_set_items",
        {"permission_set_id": access_manager_id, "permission": "delete"},
        "valid_permission",
    )
    await assert_rejected(
        "permission_set_items",
        {"permission_set_id": access_manager_id, "permission": "manage_access"},
        "(?i)unique|primary key|duplicate",
    )

    # Groups: the provider is local, ldap or oauth2:{idp_name}, and keys are unique per
    # provider.
    await insert("user_groups", {"provider": "ldap", "group_key": "search"})
    await insert("user_groups", {"provider": "local", "group_key": "search"})
    for provider in ("oauth2:", "OAUTH2:google", "saml", "oauth2:google "):
        await assert_rejected("user_groups", {"provider": provider, "group_key": "x"}, "provider")
    await assert_rejected(
        "user_groups",
        {"provider": "oauth2:google", "group_key": "search"},
        "(?i)unique|duplicate",
    )
    await assert_rejected("user_groups", {"provider": "local", "group_key": ""}, "valid_group_key")
    await assert_rejected(
        "user_groups",
        {"provider": "local", "group_key": "a", "display_name": " A"},
        "valid_display_name",
    )

    # Attributes may have several values per key, but no blank or padded keys or values.
    await insert(
        "user_group_memberships", {"user_group_id": ids["group_id"], "user_id": ids["user_id"]}
    )
    for value in ("search", "support"):
        await insert(
            "user_group_attributes",
            {"user_group_id": ids["group_id"], "key": "team", "value": value},
        )
        await insert("user_attributes", {"user_id": ids["user_id"], "key": "team", "value": value})
    await assert_rejected(
        "user_attributes", {"user_id": ids["user_id"], "key": "team ", "value": "x"}, "valid_key"
    )
    await assert_rejected(
        "user_group_attributes",
        {"user_group_id": ids["group_id"], "key": "team", "value": ""},
        "valid_value",
    )

    # Resource attributes must point at a resource of their type.
    await insert(
        "resource_attributes",
        {
            "resource_type": "projects",
            "project_id": ids["project_id"],
            "key": "team",
            "value": "search",
        },
    )
    await assert_rejected(
        "resource_attributes",
        {"resource_type": "projects", "key": "team", "value": "search"},
        "project_id_matches_resource_type",
    )
    await assert_rejected(
        "resource_attributes",
        {"resource_type": "project", "key": "team", "value": "x"},
        "valid_resource_type",
    )
    await assert_rejected(
        "resource_attributes",
        {
            "resource_type": "projects",
            "project_id": ids["project_id"],
            "key": "team",
            "value": "search",
        },
        "(?i)unique|duplicate",
    )

    # Every valid policy shape is admitted.
    dynamic_group_filter = {
        "resource_attribute_key": "team",
        "subject_type": "group",
        "subject_attribute_key": "team",
        "operator": "intersects",
    }
    valid_policies: list[dict[str, Any]] = [
        # Everyone can view every project.
        {"permission_set_id": ids["viewer_id"]},
        # A user can edit one project.
        {
            "user_id": ids["user_id"],
            "permission_set_id": ids["editor_id"],
            "project_id": ids["project_id"],
        },
        # A role can edit projects whose team is search.
        {
            "user_role_id": ids["role_id"],
            "permission_set_id": ids["editor_id"],
            "resource_attribute_key": "team",
            "resource_attribute_value": "search",
        },
        # Everyone can view projects whose team is one of their groups' teams.
        {"permission_set_id": ids["viewer_id"], **dynamic_group_filter},
        # A group can view projects in their members' region.
        {
            "user_group_id": ids["group_id"],
            "permission_set_id": ids["viewer_id"],
            "resource_attribute_key": "region",
            "subject_type": "user",
            "subject_attribute_key": "region",
            "operator": "equals",
        },
    ]
    for policy in valid_policies:
        await insert("access_policies", {"resource_type": "projects", **policy})

    # A duplicate grant is rejected, including one whose subject is everyone.
    for policy in valid_policies[:2]:
        await assert_rejected(
            "access_policies",
            {"resource_type": "projects", **policy},
            "(?i)unique|duplicate",
        )

    invalid_policies: list[tuple[dict[str, Any], str]] = [
        ({"user_id": ids["user_id"], "user_group_id": ids["group_id"]}, "at_most_one_subject"),
        ({"user_id": ids["user_id"], "user_role_id": ids["role_id"]}, "at_most_one_subject"),
        ({"resource_type": "project"}, "valid_resource_type"),
        (
            {
                "project_id": ids["project_id"],
                "resource_attribute_key": "team",
                "resource_attribute_value": "x",
            },
            "resource_id_excludes_attribute_filter",
        ),
        ({"resource_attribute_key": "team"}, "valid_attribute_filter"),
        ({"resource_attribute_value": "search"}, "valid_attribute_filter"),
        (
            {
                "resource_attribute_key": "team",
                "resource_attribute_value": "x",
                "operator": "equals",
            },
            "valid_attribute_filter",
        ),
        ({**dynamic_group_filter, "resource_attribute_value": "x"}, "valid_attribute_filter"),
        ({**dynamic_group_filter, "operator": None}, "valid_attribute_filter"),
        ({**dynamic_group_filter, "subject_attribute_key": None}, "valid_attribute_filter"),
        ({**dynamic_group_filter, "subject_type": None}, "valid_attribute_filter"),
        ({**dynamic_group_filter, "subject_type": "role"}, "valid_subject_type"),
        ({**dynamic_group_filter, "operator": "contains"}, "valid_operator"),
        (
            {"resource_attribute_key": " team", "resource_attribute_value": "x"},
            "valid_resource_attribute_key",
        ),
        (
            {"resource_attribute_key": "team", "resource_attribute_value": ""},
            "valid_resource_attribute_value",
        ),
        ({**dynamic_group_filter, "subject_attribute_key": ""}, "valid_subject_attribute_key"),
    ]
    for policy, match in invalid_policies:
        await assert_rejected(
            "access_policies",
            {"resource_type": "projects", "permission_set_id": ids["editor_id"], **policy},
            match,
        )

    if _db_backend == "postgresql":
        # The test connection does not enforce SQLite foreign keys.
        def delete_permission_set(connection: Connection) -> None:
            connection.execute(
                sa.text("DELETE FROM permission_sets WHERE id = :id"), {"id": ids["viewer_id"]}
            )

        with pytest.raises(Exception, match="(?i)foreign key"):
            await _run_async(_engine, delete_permission_set)

        def delete_project(connection: Connection) -> tuple[int, int]:
            connection.execute(
                sa.text("DELETE FROM projects WHERE id = :id"), {"id": ids["project_id"]}
            )
            connection.commit()
            return (
                connection.execute(
                    sa.text("SELECT count(*) FROM access_policies WHERE project_id IS NOT NULL")
                ).scalar_one(),
                connection.execute(
                    sa.text("SELECT count(*) FROM resource_attributes")
                ).scalar_one(),
            )

        assert await _run_async(_engine, delete_project) == (0, 0)

    await _down(_engine, _alembic_config, _DOWN, _schema)
    assert not (await _run_async(_engine, _list_table_names)) & set(_NEW_TABLES)
