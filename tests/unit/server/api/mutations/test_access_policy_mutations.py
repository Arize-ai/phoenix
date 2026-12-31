from datetime import datetime, timezone
from typing import Any, Optional

import httpx2
from sqlalchemy import select
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.api.auth import IsAdmin, IsLocked, IsNotReadOnly, IsNotViewer
from phoenix.server.api.mutations import Mutation
from phoenix.server.api.queries import Query
from phoenix.server.types import DbSessionFactory
from tests.unit.server.api.routers.v1._auth import _add_user, _api_key, _auth_app, _bearer

CREATE_ACCESS_POLICY = """
mutation ($input: CreateAccessPolicyInput!) {
  createAccessPolicy(input: $input) {
    node {
      id
      name
      description
      resourceType
      subject {
        __typename
        ... on User { id }
        ... on UserRole { id name }
        ... on UserGroup { id displayName memberCount }
      }
      permissionSet { id name permissions }
      project { id }
      conditions { resourceAttributeKey }
    }
  }
}
"""

LIST_ACCESS_POLICIES = """
query {
  accessPolicies(first: 100) {
    edges { node { name subject { __typename } project { id } } }
  }
  permissionSets(first: 100) {
    edges { node { name isBuiltIn permissions } }
  }
}
"""


async def _execute(
    client: httpx2.AsyncClient,
    headers: dict[str, str],
    query: str,
    variables: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    response = await client.post(
        "/graphql", json={"query": query, "variables": variables or {}}, headers=headers
    )
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


async def _built_in_permission_set_id(db: DbSessionFactory, name: str) -> str:
    async with db() as session:
        permission_set_id = await session.scalar(
            select(models.PermissionSet.id).filter_by(name=name, is_built_in=True)
        )
    assert permission_set_id is not None
    return str(GlobalID("PermissionSet", str(permission_set_id)))


async def _user_role_id(db: DbSessionFactory, name: models.UserRoleName) -> str:
    async with db() as session:
        user_role_id = await session.scalar(select(models.UserRole.id).filter_by(name=name))
    assert user_role_id is not None
    return str(GlobalID("UserRole", str(user_role_id)))


async def test_create_access_policy_grants_project_read(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        member = await _add_user(db, "MEMBER")
        store = app.state.get_token_store()
        admin_headers = _bearer(await _api_key(store, admin))
        member_headers = _bearer(await _api_key(store, member))
        async with db() as session:
            project = models.Project(name="search")
            session.add(project)
        project_id = str(GlobalID("Project", str(project.id)))
        viewer_id = await _built_in_permission_set_id(db, "Resource Viewer")
        assert (await client.get("v1/projects/search", headers=member_headers)).status_code == 404

        result = await _execute(
            client,
            admin_headers,
            CREATE_ACCESS_POLICY,
            {
                "input": {
                    "name": "  Search readers ",
                    "description": "On-call needs traces",
                    "subject": {"userId": str(GlobalID("User", str(member.id)))},
                    "permissionSetId": viewer_id,
                    "resourceType": "PROJECTS",
                    "projectId": project_id,
                }
            },
        )

        assert "errors" not in result
        node = result["data"]["createAccessPolicy"]["node"]
        assert node["name"] == "Search readers"
        assert node["description"] == "On-call needs traces"
        assert node["resourceType"] == "PROJECTS"
        assert node["subject"] == {
            "__typename": "User",
            "id": str(GlobalID("User", str(member.id))),
        }
        assert node["permissionSet"] == {
            "id": viewer_id,
            "name": "Resource Viewer",
            "permissions": ["READ"],
        }
        assert node["project"] == {"id": project_id}
        assert node["conditions"] == []
        assert (await client.get("v1/projects/search", headers=member_headers)).status_code == 200


async def test_create_access_policy_for_role_and_everyone(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        headers = _bearer(await _api_key(app.state.get_token_store(), admin))
        async with db() as session:
            writers = models.PermissionSet(name="Writers", is_built_in=False)
            session.add(writers)
            await session.flush()
            session.add_all(
                [
                    models.PermissionSetItem(permission_set_id=writers.id, permission="write"),
                    models.PermissionSetItem(permission_set_id=writers.id, permission="read"),
                ]
            )
        writers_id = str(GlobalID("PermissionSet", str(writers.id)))
        member_role_id = await _user_role_id(db, "MEMBER")
        for subject in ({"userRoleId": member_role_id}, {"everyone": True}):
            result = await _execute(
                client,
                headers,
                CREATE_ACCESS_POLICY,
                {
                    "input": {
                        "subject": subject,
                        "permissionSetId": writers_id,
                        "resourceType": "PROJECTS",
                    }
                },
            )
            assert "errors" not in result
        listed = await _execute(client, headers, LIST_ACCESS_POLICIES)
        assert "errors" not in listed
        created = [
            edge["node"]
            for edge in listed["data"]["accessPolicies"]["edges"]
            if edge["node"]["name"] is None
        ]
        assert created == [
            {"name": None, "subject": {"__typename": "UserRole"}, "project": None},
            {"name": None, "subject": None, "project": None},
        ]
        permission_sets = [edge["node"] for edge in listed["data"]["permissionSets"]["edges"]]
        assert {"name": "Resource Viewer", "isBuiltIn": True, "permissions": ["READ"]} in (
            permission_sets
        )
        assert {"name": "Writers", "isBuiltIn": False, "permissions": ["READ", "WRITE"]} in (
            permission_sets
        )


LIST_USER_GROUPS = """
query {
  userGroups(first: 100) {
    edges {
      node {
        id groupKey displayName provider memberCount accessPolicyCount
        members(first: 1) { edges { node { id } } }
      }
    }
  }
}
"""


async def test_create_access_policy_for_user_group(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        member = await _add_user(db, "MEMBER")
        other_member = await _add_user(db, "MEMBER")
        store = app.state.get_token_store()
        admin_headers = _bearer(await _api_key(store, admin))
        member_headers = _bearer(await _api_key(store, member))
        async with db() as session:
            project = models.Project(name="search")
            group = models.UserGroup(provider="local", group_key="ml", display_name="ML team")
            empty_group = models.UserGroup(provider="ldap", group_key="ops", display_name=None)
            session.add_all([project, group, empty_group])
            await session.flush()
            session.add_all(
                [
                    models.UserGroupMembership(user_group_id=group.id, user_id=member.id),
                    models.UserGroupMembership(user_group_id=group.id, user_id=other_member.id),
                ]
            )
        group_id = str(GlobalID("UserGroup", str(group.id)))

        listed = await _execute(client, admin_headers, LIST_USER_GROUPS)
        assert "errors" not in listed
        assert [edge["node"] for edge in listed["data"]["userGroups"]["edges"]] == [
            {
                "id": group_id,
                "groupKey": "ml",
                "displayName": "ML team",
                "provider": "local",
                "memberCount": 2,
                "accessPolicyCount": 0,
                "members": {"edges": [{"node": {"id": str(GlobalID("User", str(member.id)))}}]},
            },
            {
                "id": str(GlobalID("UserGroup", str(empty_group.id))),
                "groupKey": "ops",
                "displayName": None,
                "provider": "ldap",
                "memberCount": 0,
                "accessPolicyCount": 0,
                "members": {"edges": []},
            },
        ]
        member_listed = await _execute(client, member_headers, LIST_USER_GROUPS)
        assert member_listed["errors"][0]["message"] == "Only admin can perform this action"
        assert (await client.get("v1/projects/search", headers=member_headers)).status_code == 404

        result = await _execute(
            client,
            admin_headers,
            CREATE_ACCESS_POLICY,
            {
                "input": {
                    "subject": {"userGroupId": group_id},
                    "permissionSetId": await _built_in_permission_set_id(db, "Resource Viewer"),
                    "resourceType": "PROJECTS",
                    "projectId": str(GlobalID("Project", str(project.id))),
                }
            },
        )

        assert "errors" not in result
        assert result["data"]["createAccessPolicy"]["node"]["subject"] == {
            "__typename": "UserGroup",
            "id": group_id,
            "displayName": "ML team",
            "memberCount": 2,
        }
        assert (await client.get("v1/projects/search", headers=member_headers)).status_code == 200
        relisted = await _execute(client, admin_headers, LIST_USER_GROUPS)
        assert [
            edge["node"]["accessPolicyCount"] for edge in relisted["data"]["userGroups"]["edges"]
        ] == [1, 0]


async def test_create_access_policy_rejects_bad_references(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        headers = _bearer(await _api_key(app.state.get_token_store(), admin))
        viewer_id = await _built_in_permission_set_id(db, "Resource Viewer")
        async with db() as session:
            deleted_project = models.Project(name="gone")
            session.add(deleted_project)
            await session.flush()
            deleted_project.deleted_at = datetime.now(timezone.utc)
        base_input = {"permissionSetId": viewer_id, "resourceType": "PROJECTS"}
        cases: list[tuple[dict[str, Any], str]] = [
            (
                {"subject": {"everyone": True}, "permissionSetId": "UGVybWlzc2lvblNldDo5OTk="},
                "Unknown permission set",
            ),
            (
                {
                    "subject": {"everyone": True},
                    "projectId": str(GlobalID("Project", str(deleted_project.id))),
                },
                "Unknown project",
            ),
            ({"subject": {"userRoleId": await _user_role_id(db, "SYSTEM")}}, "Unknown user role"),
            ({"subject": {"userId": str(GlobalID("User", "999999"))}}, "Unknown user"),
            (
                {"subject": {"userGroupId": str(GlobalID("UserGroup", "999999"))}},
                "Unknown user group",
            ),
            ({"subject": {"everyone": False}}, "everyone must be true"),
            ({"subject": {"everyone": True}, "name": "   "}, "Name cannot be empty"),
        ]
        for overrides, message in cases:
            result = await _execute(
                client, headers, CREATE_ACCESS_POLICY, {"input": {**base_input, **overrides}}
            )
            assert message in result["errors"][0]["message"], overrides
        async with db() as session:
            num_policies_without_role = len(
                (
                    await session.scalars(
                        select(models.AccessPolicy).where(
                            models.AccessPolicy.user_role_id.is_(None)
                        )
                    )
                ).all()
            )
        assert num_policies_without_role == 0


async def test_create_access_policy_rejects_duplicate_name(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        headers = _bearer(await _api_key(app.state.get_token_store(), admin))
        variables = {
            "input": {
                "name": "Everyone reads",
                "subject": {"everyone": True},
                "permissionSetId": await _built_in_permission_set_id(db, "Resource Viewer"),
                "resourceType": "PROJECTS",
            }
        }
        assert "errors" not in await _execute(client, headers, CREATE_ACCESS_POLICY, variables)
        result = await _execute(client, headers, CREATE_ACCESS_POLICY, variables)
        assert result["errors"][0]["message"] == "An access policy with this name already exists"


async def test_access_policies_are_admin_only(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        member = await _add_user(db, "MEMBER")
        headers = _bearer(await _api_key(app.state.get_token_store(), member))
        listed = await _execute(client, headers, LIST_ACCESS_POLICIES)
        assert listed["errors"][0]["message"] == "Only admin can perform this action"
        created = await _execute(
            client,
            headers,
            CREATE_ACCESS_POLICY,
            {
                "input": {
                    "subject": {"everyone": True},
                    "permissionSetId": await _built_in_permission_set_id(db, "Resource Viewer"),
                    "resourceType": "PROJECTS",
                }
            },
        )
        assert created["errors"][0]["message"] == "Only admin can perform this action"
        async with db() as session:
            num_policies_without_role = len(
                (
                    await session.scalars(
                        select(models.AccessPolicy).where(
                            models.AccessPolicy.user_role_id.is_(None)
                        )
                    )
                ).all()
            )
        assert num_policies_without_role == 0


def test_create_access_policy_is_an_admin_gated_mutation_not_a_query() -> None:
    query_fields = {field.python_name for field in Query.__strawberry_definition__.fields}  # type: ignore[attr-defined]
    assert "create_access_policy" not in query_fields
    mutation_field = next(
        field
        for field in Mutation.__strawberry_definition__.fields  # type: ignore[attr-defined]
        if field.python_name == "create_access_policy"
    )
    assert {IsNotReadOnly, IsNotViewer, IsAdmin, IsLocked} <= set(mutation_field.permission_classes)
