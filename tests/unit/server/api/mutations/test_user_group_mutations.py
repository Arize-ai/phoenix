from typing import Any

from sqlalchemy import select
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.api.auth import IsAdmin, IsLocked, IsNotReadOnly, IsNotViewer
from phoenix.server.api.mutations import Mutation
from phoenix.server.api.queries import Query
from phoenix.server.types import DbSessionFactory
from tests.unit.server.api.mutations.test_access_policy_mutations import _execute
from tests.unit.server.api.routers.v1._auth import _add_user, _api_key, _auth_app, _bearer

USER_GROUP_FIELDS = """
  id
  provider
  groupKey
  displayName
  memberCount
  members(first: 10) { edges { node { id } } }
"""

CREATE_USER_GROUP = f"""
mutation ($input: CreateUserGroupInput!) {{
  createUserGroup(input: $input) {{ node {{ {USER_GROUP_FIELDS} }} }}
}}
"""

PATCH_USER_GROUP = f"""
mutation ($input: PatchUserGroupInput!) {{
  patchUserGroup(input: $input) {{ node {{ {USER_GROUP_FIELDS} }} }}
}}
"""

DELETE_USER_GROUP = """
mutation ($input: DeleteUserGroupInput!) {
  deleteUserGroup(input: $input) { id }
}
"""


def _user_gid(user: models.User) -> str:
    return str(GlobalID("User", str(user.id)))


def _member_gids(node: dict[str, Any]) -> list[str]:
    return [edge["node"]["id"] for edge in node["members"]["edges"]]


async def test_create_patch_and_delete_local_user_group(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        first_member = await _add_user(db, "MEMBER")
        second_member = await _add_user(db, "VIEWER")
        headers = _bearer(await _api_key(app.state.get_token_store(), admin))

        created = await _execute(
            client,
            headers,
            CREATE_USER_GROUP,
            {"input": {"displayName": "  Reviewers ", "memberIds": [_user_gid(first_member)]}},
        )
        assert "errors" not in created
        node = created["data"]["createUserGroup"]["node"]
        assert node["provider"] == "local"
        assert node["displayName"] == "Reviewers"
        assert node["groupKey"] == "Reviewers"
        assert node["memberCount"] == 1
        assert _member_gids(node) == [_user_gid(first_member)]
        group_gid = node["id"]

        patched = await _execute(
            client,
            headers,
            PATCH_USER_GROUP,
            {
                "input": {
                    "id": group_gid,
                    "displayName": "Trace reviewers",
                    "addMemberIds": [_user_gid(second_member), _user_gid(first_member)],
                }
            },
        )
        assert "errors" not in patched
        node = patched["data"]["patchUserGroup"]["node"]
        assert node["displayName"] == "Trace reviewers"
        assert node["groupKey"] == "Reviewers"
        assert _member_gids(node) == [_user_gid(first_member), _user_gid(second_member)]

        patched = await _execute(
            client,
            headers,
            PATCH_USER_GROUP,
            {"input": {"id": group_gid, "removeMemberIds": [_user_gid(first_member)]}},
        )
        assert "errors" not in patched
        assert _member_gids(patched["data"]["patchUserGroup"]["node"]) == [_user_gid(second_member)]

        async with db() as session:
            permission_set_id = await session.scalar(
                select(models.PermissionSet.id).filter_by(name="Resource Viewer")
            )
            group_id = int(GlobalID.from_id(group_gid).node_id)
            session.add(
                models.AccessPolicy(
                    user_group_id=group_id,
                    permission_set_id=permission_set_id,
                    resource_type="projects",
                )
            )
        deleted = await _execute(client, headers, DELETE_USER_GROUP, {"input": {"id": group_gid}})
        assert "errors" not in deleted
        assert deleted["data"]["deleteUserGroup"]["id"] == group_gid
        async with db() as session:
            assert await session.get(models.UserGroup, group_id) is None
            assert (
                await session.scalar(select(models.AccessPolicy).filter_by(user_group_id=group_id))
                is None
            )


async def test_user_group_mutations_reject_bad_input(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        headers = _bearer(await _api_key(app.state.get_token_store(), admin))
        async with db() as session:
            synced_group = models.UserGroup(provider="ldap", group_key="ops", display_name="Ops")
            system_user_id = await session.scalar(
                select(models.User.id)
                .join(models.UserRole)
                .filter(models.UserRole.name == "SYSTEM")
            )
            session.add(synced_group)
        synced_gid = str(GlobalID("UserGroup", str(synced_group.id)))
        created = await _execute(
            client, headers, CREATE_USER_GROUP, {"input": {"displayName": "Reviewers"}}
        )
        local_gid = created["data"]["createUserGroup"]["node"]["id"]
        cases: list[tuple[str, dict[str, Any], str]] = [
            (CREATE_USER_GROUP, {"displayName": "   "}, "Name cannot be empty"),
            (
                CREATE_USER_GROUP,
                {"displayName": "Bots", "memberIds": [str(GlobalID("User", str(system_user_id)))]},
                "Unknown user",
            ),
            (
                PATCH_USER_GROUP,
                {"id": synced_gid, "displayName": "Operations"},
                "Only groups managed in Phoenix can be changed",
            ),
            (
                PATCH_USER_GROUP,
                {"id": str(GlobalID("UserGroup", "999999")), "displayName": "Gone"},
                "Unknown user group",
            ),
            (
                PATCH_USER_GROUP,
                {
                    "id": local_gid,
                    "addMemberIds": [_user_gid(admin)],
                    "removeMemberIds": [_user_gid(admin)],
                },
                "cannot be both added to and removed from",
            ),
            (
                DELETE_USER_GROUP,
                {"id": synced_gid},
                "Only groups managed in Phoenix can be changed",
            ),
            (
                CREATE_USER_GROUP,
                {"displayName": "Reviewers"},
                "A group with this name already exists",
            ),
        ]
        for mutation, variables, message in cases:
            result = await _execute(client, headers, mutation, {"input": variables})
            assert message in result["errors"][0]["message"], variables
        async with db() as session:
            assert (await session.get(models.UserGroup, synced_group.id)) is not None
            assert (
                await session.scalar(
                    select(models.UserGroup).filter_by(provider="local", group_key="Bots")
                )
                is None
            )


async def test_user_group_mutations_are_admin_only(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        member = await _add_user(db, "MEMBER")
        headers = _bearer(await _api_key(app.state.get_token_store(), member))
        result = await _execute(
            client, headers, CREATE_USER_GROUP, {"input": {"displayName": "Reviewers"}}
        )
        assert result["errors"][0]["message"] == "Only admin can perform this action"
        async with db() as session:
            assert await session.scalar(select(models.UserGroup)) is None


def test_user_group_mutations_are_admin_gated_mutations_not_queries() -> None:
    query_fields = {field.python_name for field in Query.__strawberry_definition__.fields}  # type: ignore[attr-defined]
    mutation_fields = {
        field.python_name: field
        for field in Mutation.__strawberry_definition__.fields  # type: ignore[attr-defined]
    }
    for name in ("create_user_group", "patch_user_group", "delete_user_group"):
        assert name not in query_fields
        assert {IsNotReadOnly, IsNotViewer, IsAdmin, IsLocked} <= set(
            mutation_fields[name].permission_classes
        )
