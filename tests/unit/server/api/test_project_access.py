from typing import Any

import httpx2
import pytest
from sqlalchemy import delete, select
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.types import DbSessionFactory
from tests.unit.server.api.routers.v1._auth import _add_user, _api_key, _auth_app, _bearer

_PROJECT_LIST_QUERY = """
query ($name: String!) {
  projects(first: 10) { edges { node { name } } }
  projectCount
  getProjectByName(name: $name) { name }
  searchResources(query: "project") { ... on Project { name } }
}
"""

_PROJECT_NODE_QUERY = """
query ($projectId: ID!) { node(id: $projectId) { ... on Project { name } } }
"""

_PATCH_PROJECT_MUTATION = """
mutation ($projectId: ID!) {
  patchProject(input: {id: $projectId, description: "patched"}) { project { description } }
}
"""

_CLEAR_PROJECT_MUTATION = """
mutation ($projectId: ID!) { clearProject(input: {id: $projectId}) { __typename } }
"""

_DELETE_PROJECT_MUTATION = """
mutation ($projectId: ID!) { deleteProject(id: $projectId) { __typename } }
"""


async def _post_graphql(
    client: httpx2.AsyncClient,
    *,
    headers: dict[str, str],
    query: str,
    variables: dict[str, Any],
) -> dict[str, Any]:
    response = await client.post(
        "/graphql", json={"query": query, "variables": variables}, headers=headers
    )
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


def _project_global_id(project: models.Project) -> str:
    return str(GlobalID("Project", str(project.id)))


async def _add_permission_set(
    db: DbSessionFactory, *, permissions: tuple[models.AccessPermission, ...]
) -> int:
    async with db() as session:
        permission_set = models.PermissionSet(name="+".join(permissions), is_built_in=False)
        session.add(permission_set)
        await session.flush()
        session.add_all(
            models.PermissionSetItem(permission_set_id=permission_set.id, permission=permission)
            for permission in permissions
        )
        return permission_set.id


async def _grant_project(
    db: DbSessionFactory, *, user: models.User, project: models.Project, permission_set_id: int
) -> None:
    async with db() as session:
        session.add(
            models.AccessPolicy(
                user_id=user.id,
                resource_type=models.Project.__tablename__,
                project_id=project.id,
                permission_set_id=permission_set_id,
            )
        )


async def test_project_queries_return_only_readable_projects(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        member = await _add_user(db, "MEMBER")
        headers = _bearer(await _api_key(app.state.get_token_store(), member))
        async with db() as session:
            visible = models.Project(name="visible project")
            hidden = models.Project(name="hidden project")
            session.add_all([visible, hidden])
        readers = await _add_permission_set(db, permissions=("read",))
        await _grant_project(db, user=member, project=visible, permission_set_id=readers)

        result = await _post_graphql(
            client, headers=headers, query=_PROJECT_LIST_QUERY, variables={"name": hidden.name}
        )
        assert "errors" not in result
        assert result["data"] == {
            "projects": {"edges": [{"node": {"name": "visible project"}}]},
            "projectCount": 1,
            "getProjectByName": None,
            "searchResources": [{"name": "visible project"}],
        }
        visible_node = await _post_graphql(
            client,
            headers=headers,
            query=_PROJECT_NODE_QUERY,
            variables={"projectId": _project_global_id(visible)},
        )
        assert visible_node["data"] == {"node": {"name": "visible project"}}
        hidden_node = await _post_graphql(
            client,
            headers=headers,
            query=_PROJECT_NODE_QUERY,
            variables={"projectId": _project_global_id(hidden)},
        )
        assert hidden_node["errors"][0]["message"].startswith("Unknown node")


async def test_admin_project_queries_require_role_policy(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        headers = _bearer(await _api_key(app.state.get_token_store(), admin))
        async with db() as session:
            session.add(models.Project(name="restricted project"))

        async def count_projects() -> int:
            result = await _post_graphql(
                client, headers=headers, query="query { projectCount }", variables={}
            )
            count: int = result["data"]["projectCount"]
            return count

        assert await count_projects() == 1
        async with db() as session:
            await session.execute(
                delete(models.AccessPolicy).where(
                    models.AccessPolicy.user_role_id == admin.user_role_id
                )
            )
        assert await count_projects() == 0


@pytest.mark.parametrize(
    "mutation",
    [
        pytest.param(_PATCH_PROJECT_MUTATION, id="patch"),
        pytest.param(_CLEAR_PROJECT_MUTATION, id="clear"),
        pytest.param(_DELETE_PROJECT_MUTATION, id="delete"),
    ],
)
async def test_project_mutations_require_write_permission(
    db: DbSessionFactory, mutation: str
) -> None:
    async with _auth_app(db) as (app, client):
        member = await _add_user(db, "MEMBER")
        headers = _bearer(await _api_key(app.state.get_token_store(), member))
        async with db() as session:
            project = models.Project(name="guarded project")
            session.add(project)
        variables = {"projectId": _project_global_id(project)}

        hidden = await _post_graphql(client, headers=headers, query=mutation, variables=variables)
        assert hidden["errors"][0]["message"].startswith("Unknown project")

        readers = await _add_permission_set(db, permissions=("read",))
        await _grant_project(db, user=member, project=project, permission_set_id=readers)
        read_only = await _post_graphql(
            client, headers=headers, query=mutation, variables=variables
        )
        assert read_only["errors"][0]["message"].startswith("Not authorized to modify project")
        async with db() as session:
            stored_project = await session.get(models.Project, project.id)
            assert stored_project is not None
            assert stored_project.description is None
            assert stored_project.deleted_at is None

        writers = await _add_permission_set(db, permissions=("write",))
        await _grant_project(db, user=member, project=project, permission_set_id=writers)
        writable = await _post_graphql(client, headers=headers, query=mutation, variables=variables)
        assert "errors" not in writable


async def test_admin_can_delete_project_through_default_policy(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        headers = _bearer(await _api_key(app.state.get_token_store(), admin))
        async with db() as session:
            project = models.Project(name="admin project")
            session.add(project)
        result = await _post_graphql(
            client,
            headers=headers,
            query=_DELETE_PROJECT_MUTATION,
            variables={"projectId": _project_global_id(project)},
        )
        assert "errors" not in result
        async with db() as session:
            deleted_at = await session.scalar(
                select(models.Project.deleted_at).where(models.Project.id == project.id)
            )
        assert deleted_at is not None
