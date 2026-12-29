import pytest
from sqlalchemy import delete, select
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
                    scope="all",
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
                    scope="resource",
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
                        resource_type=models.Project.__tablename__,
                        scope="all",
                        permission_set_id=writers.id,
                    ),
                    models.AccessPolicy(
                        resource_type=models.Project.__tablename__,
                        scope="conditions",
                        permission_set_id=readers.id,
                        user_group_id=group.id,
                        conditions=[
                            models.AccessPolicyCondition(
                                resource_attribute_key="team",
                                resource_attribute_value="Search",
                            )
                        ],
                    ),
                    models.AccessPolicy(
                        resource_type=models.Project.__tablename__,
                        scope="conditions",
                        permission_set_id=readers.id,
                        conditions=[
                            models.AccessPolicyCondition(
                                resource_attribute_key="team",
                                subject_attribute_key="team",
                                subject_type="user",
                                operator="equals",
                            )
                        ],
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
                    scope="resource",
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


@pytest.mark.parametrize("subject_type", ["user", "group"])
@pytest.mark.parametrize("operator", ["equals", "intersects"])
async def test_dynamic_project_attributes(
    db: DbSessionFactory,
    subject_type: models.AccessPolicySubjectType,
    operator: models.AccessPolicyOperator,
) -> None:
    async with _auth_app(db) as (app, client):
        member = await _add_user(db, "MEMBER")
        other = await _add_user(db, "MEMBER")
        store = app.state.get_token_store()
        headers = _bearer(await _api_key(store, member))
        other_headers = _bearer(await _api_key(store, other))
        async with db() as session:
            viewer_id = (
                await session.scalars(
                    select(models.PermissionSet.id).filter_by(name="Resource Viewer")
                )
            ).one()
            team = models.UserGroup(provider="local", group_key="research")
            session.add(team)
            await session.flush()
            session.add(models.UserGroupMembership(user_id=member.id, user_group_id=team.id))
            session.add(
                models.AccessPolicy(
                    resource_type=models.Project.__tablename__,
                    scope="conditions",
                    permission_set_id=viewer_id,
                    conditions=[
                        models.AccessPolicyCondition(
                            subject_type=subject_type,
                            operator=operator,
                            subject_attribute_key="regions",
                            resource_attribute_key="locations",
                        )
                    ],
                )
            )
            for name, values in {
                "exact": ["US", "EU"],
                "subset": ["EU"],
                "superset": ["EU", "US", "CA"],
                "disjoint": ["CA"],
                "missing": [],
            }.items():
                project = models.Project(name=name)
                session.add(project)
                await session.flush()
                session.add_all(
                    models.ResourceAttribute(
                        resource_type=models.Project.__tablename__,
                        project_id=project.id,
                        key="locations",
                        value=value,
                    )
                    for value in values
                )
        url = "v1/projects"
        assert (await client.get(url, headers=headers)).json()["data"] == []
        async with db() as session:
            for value in ("EU", "US"):
                if subject_type == "user":
                    session.add(models.UserAttribute(user_id=member.id, key="regions", value=value))
                else:
                    session.add(
                        models.UserGroupAttribute(user_group_id=team.id, key="regions", value=value)
                    )
        expected = {"exact"} if operator == "equals" else {"exact", "subset", "superset"}
        response = await client.get(url, headers=headers)
        assert {row["name"] for row in response.json()["data"]} == expected
        assert (await client.get(f"{url}/exact", headers=headers)).status_code == 200
        assert (await client.get(f"{url}/disjoint", headers=headers)).status_code == 404
        assert (await client.get(url, headers=other_headers)).json()["data"] == []


async def test_group_policy_only_uses_attributes_of_eligible_groups(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        member = await _add_user(db, "MEMBER")
        headers = _bearer(await _api_key(app.state.get_token_store(), member))
        async with db() as session:
            viewer_id = (
                await session.scalars(
                    select(models.PermissionSet.id).filter_by(name="Resource Viewer")
                )
            ).one()
            search = models.UserGroup(provider="local", group_key="search")
            support = models.UserGroup(provider="local", group_key="support")
            project = models.Project(name="tickets")
            session.add_all([search, support, project])
            await session.flush()
            for group in (search, support):
                session.add(models.UserGroupMembership(user_id=member.id, user_group_id=group.id))
                session.add(
                    models.UserGroupAttribute(
                        user_group_id=group.id, key="team", value=group.group_key
                    )
                )
            session.add(
                models.ResourceAttribute(
                    resource_type=models.Project.__tablename__,
                    project_id=project.id,
                    key="team",
                    value="support",
                )
            )
            policy = models.AccessPolicy(
                resource_type=models.Project.__tablename__,
                scope="conditions",
                permission_set_id=viewer_id,
                user_group_id=search.id,
                conditions=[
                    models.AccessPolicyCondition(
                        subject_type="group",
                        operator="equals",
                        resource_attribute_key="team",
                        subject_attribute_key="team",
                    )
                ],
            )
            session.add(policy)
        url = "v1/projects/tickets"
        assert (await client.get(url, headers=headers)).status_code == 404
        async with db() as session:
            stored = await session.get(models.AccessPolicy, policy.id)
            assert stored is not None
            stored.user_group_id = None
        assert (await client.get(url, headers=headers)).status_code == 200
        async with db() as session:
            await session.execute(
                delete(models.UserGroupMembership).where(
                    models.UserGroupMembership.user_group_id == support.id,
                    models.UserGroupMembership.user_id == member.id,
                )
            )
        assert (await client.get(url, headers=headers)).status_code == 404


async def test_policy_conditions_must_all_be_met(db: DbSessionFactory) -> None:
    async with _auth_app(db) as (app, client):
        member = await _add_user(db, "MEMBER")
        headers = _bearer(await _api_key(app.state.get_token_store(), member))
        async with db() as session:
            viewer_id = (
                await session.scalars(
                    select(models.PermissionSet.id).filter_by(name="Resource Viewer")
                )
            ).one()
            session.add(models.UserAttribute(user_id=member.id, key="team", value="search"))
            projects = {
                "both": {"team": "search", "env": "prod"},
                "team_only": {"team": "search", "env": "dev"},
                "env_only": {"team": "support", "env": "prod"},
            }
            for name, attributes in projects.items():
                project = models.Project(name=name)
                session.add(project)
                await session.flush()
                session.add_all(
                    models.ResourceAttribute(
                        resource_type=models.Project.__tablename__,
                        project_id=project.id,
                        key=key,
                        value=value,
                    )
                    for key, value in attributes.items()
                )
            policy = models.AccessPolicy(
                resource_type=models.Project.__tablename__,
                scope="conditions",
                permission_set_id=viewer_id,
                user_id=member.id,
                conditions=[
                    models.AccessPolicyCondition(
                        resource_attribute_key="env", resource_attribute_value="prod"
                    ),
                    models.AccessPolicyCondition(
                        resource_attribute_key="team",
                        subject_type="user",
                        subject_attribute_key="team",
                        operator="intersects",
                    ),
                ],
            )
            session.add(policy)

        async def project_names() -> set[str]:
            response = await client.get("v1/projects", headers=headers)
            assert response.status_code == 200
            return {project["name"] for project in response.json()["data"]}

        assert await project_names() == {"both"}
        async with db() as session:
            await session.execute(
                delete(models.AccessPolicyCondition).where(
                    models.AccessPolicyCondition.resource_attribute_key == "env"
                )
            )
        assert await project_names() == {"both", "team_only"}
        async with db() as session:
            await session.execute(delete(models.AccessPolicyCondition))
        assert await project_names() == set()
