from sqlalchemy import delete
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.types import DbSessionFactory

from ._auth import _add_user, _api_key, _auth_app, _bearer


async def test_project_read_policy(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        member = await _add_user(db, "MEMBER")
        admin = await _add_user(db, "ADMIN")
        other = await _add_user(db, "MEMBER")
        store = app.state.get_token_store()
        headers = _bearer(await _api_key(store, member))
        admin_headers = _bearer(await _api_key(store, admin))
        async with db() as session:
            visible = models.Project(name="visible")
            hidden = models.Project(name="hidden")
            session.add_all([visible, hidden])
            await session.flush()
            permission_set = models.PermissionSet(name="Readers", is_built_in=False)
            session.add(permission_set)
            await session.flush()
            viewer = permission_set.id
            session.add(models.PermissionSetItem(permission_set_id=viewer, permission="read"))
            session.add(
                models.AccessPolicy(
                    user_id=other.id,
                    resource_type=models.Project.__tablename__,
                    permission_set_id=viewer,
                )
            )
        url = "v1/projects"
        assert (await client.get(url, headers=headers)).json()["data"] == []
        async with db() as session:
            session.add(
                models.AccessPolicy(
                    user_id=member.id,
                    resource_type=models.Project.__tablename__,
                    project_id=visible.id,
                    permission_set_id=viewer,
                )
            )
        response = await client.get(f"{url}?limit=1", headers=headers)
        assert [item["name"] for item in response.json()["data"]] == ["visible"]
        assert response.json().get("next_cursor") is None
        for project, status in ((visible, 200), (hidden, 404)):
            for identifier in (project.name, str(GlobalID("Project", str(project.id)))):
                assert (
                    await client.get(f"{url}/{identifier}", headers=headers)
                ).status_code == status
        assert (await client.get(f"{url}/hidden", headers=admin_headers)).status_code == 200


async def test_additive_project_policies(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        member = await _add_user(db, "MEMBER")
        headers = _bearer(await _api_key(app.state.get_token_store(), member))
        async with db() as session:
            search = models.Project(name="search")
            support = models.Project(name="support")
            group = models.UserGroup(provider="local", group_key="research")
            readers = models.PermissionSet(name="Readers", is_built_in=False)
            writers = models.PermissionSet(name="Writers", is_built_in=False)
            session.add_all([search, support, group, readers, writers])
            await session.flush()
            session.add_all(
                [
                    models.PermissionSetItem(permission_set_id=readers.id, permission="read"),
                    models.PermissionSetItem(permission_set_id=writers.id, permission="write"),
                    models.ResourceAttribute(
                        resource_type=models.Project.__tablename__,
                        project_id=search.id,
                        key="team",
                        value="Search",
                    ),
                    models.ResourceAttribute(
                        resource_type=models.Project.__tablename__,
                        project_id=support.id,
                        key="team",
                        value="Support",
                    ),
                    models.AccessPolicy(
                        resource_type=models.Project.__tablename__, permission_set_id=writers.id
                    ),
                    models.AccessPolicy(
                        resource_type=models.Project.__tablename__,
                        permission_set_id=readers.id,
                        user_group_id=group.id,
                        resource_attribute_key="team",
                        resource_attribute_value="Search",
                    ),
                    models.AccessPolicy(
                        resource_type=models.Project.__tablename__,
                        permission_set_id=readers.id,
                        resource_attribute_key="team",
                        subject_attribute_key="team",
                        subject_type="user",
                        operator="equals",
                    ),
                ]
            )

        async def project_names() -> set[str]:
            response = await client.get("v1/projects", headers=headers)
            assert response.status_code == 200
            return {project["name"] for project in response.json()["data"]}

        assert await project_names() == set()
        async with db() as session:
            session.add(models.UserGroupMembership(user_id=member.id, user_group_id=group.id))
        assert await project_names() == {"search"}
        async with db() as session:
            session.add(
                models.AccessPolicy(
                    resource_type=models.Project.__tablename__,
                    permission_set_id=readers.id,
                    user_role_id=member.user_role_id,
                    project_id=support.id,
                )
            )
        assert await project_names() == {"search", "support"}


async def test_admin_project_reads_require_role_policy(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        admin = await _add_user(db, "ADMIN")
        headers = _bearer(await _api_key(app.state.get_token_store(), admin))
        async with db() as session:
            session.add(models.Project(name="restricted"))
        url = "v1/projects/restricted"
        assert (await client.get(url, headers=headers)).status_code == 200
        async with db() as session:
            await session.execute(
                delete(models.AccessPolicy).where(
                    models.AccessPolicy.user_role_id == admin.user_role_id
                )
            )
        assert (await client.get(url, headers=headers)).status_code == 404
        assert (await client.get("v1/projects", headers=headers)).json()["data"] == []
