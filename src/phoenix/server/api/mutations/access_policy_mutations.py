from typing import Optional

import strawberry
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from strawberry import UNSET
from strawberry.relay import GlobalID
from strawberry.types import Info

from phoenix.db import models
from phoenix.server.api.auth import IsAdmin, IsLocked, IsNotReadOnly, IsNotViewer
from phoenix.server.api.context import Context
from phoenix.server.api.exceptions import BadRequest, Conflict, NotFound
from phoenix.server.api.queries import Query
from phoenix.server.api.types.AccessPolicy import (
    AccessPolicy,
    AccessResourceType,
    to_gql_access_policy,
)
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.PermissionSet import PermissionSet
from phoenix.server.api.types.Project import Project
from phoenix.server.api.types.User import User
from phoenix.server.api.types.UserGroup import UserGroup
from phoenix.server.api.types.UserRole import UserRole


@strawberry.input(
    one_of=True,
    description="Who an access policy grants access to: a user, group or role, or everyone.",
)
class AccessPolicySubjectInput:
    user_id: Optional[GlobalID] = UNSET
    user_group_id: Optional[GlobalID] = UNSET
    user_role_id: Optional[GlobalID] = UNSET
    everyone: Optional[bool] = UNSET

    def __post_init__(self) -> None:
        if self.everyone is False:
            raise BadRequest("everyone must be true when given")


@strawberry.input
class CreateAccessPolicyInput:
    name: Optional[str] = UNSET
    description: Optional[str] = UNSET
    subject: AccessPolicySubjectInput
    permission_set_id: GlobalID
    resource_type: AccessResourceType
    project_id: Optional[GlobalID] = strawberry.field(
        default=UNSET,
        description="The one project the policy covers. Leave out to cover every project.",
    )

    def __post_init__(self) -> None:
        if isinstance(self.name, str):
            self.name = self.name.strip()
            if not self.name:
                raise BadRequest("Name cannot be empty")
        if isinstance(self.description, str):
            self.description = self.description.strip() or None


@strawberry.type
class AccessPolicyMutationPayload:
    query: Query = strawberry.field(default_factory=Query)
    node: AccessPolicy


@strawberry.type
class AccessPolicyMutationMixin:
    @strawberry.mutation(permission_classes=[IsNotReadOnly, IsNotViewer, IsAdmin, IsLocked])  # type: ignore
    async def create_access_policy(
        self,
        info: Info[Context, None],
        input: CreateAccessPolicyInput,
    ) -> AccessPolicyMutationPayload:
        subject = input.subject
        user_id = (
            from_global_id_with_expected_type(subject.user_id, User.__name__)
            if isinstance(subject.user_id, GlobalID)
            else None
        )
        user_group_id = (
            from_global_id_with_expected_type(subject.user_group_id, UserGroup.__name__)
            if isinstance(subject.user_group_id, GlobalID)
            else None
        )
        user_role_id = (
            from_global_id_with_expected_type(subject.user_role_id, UserRole.__name__)
            if isinstance(subject.user_role_id, GlobalID)
            else None
        )
        permission_set_id = from_global_id_with_expected_type(
            input.permission_set_id, PermissionSet.__name__
        )
        project_id = (
            from_global_id_with_expected_type(input.project_id, Project.__name__)
            if isinstance(input.project_id, GlobalID)
            else None
        )
        async with info.context.db() as session:
            if user_id is not None:
                user_role_name = await session.scalar(
                    select(models.UserRole.name).join(models.User).where(models.User.id == user_id)
                )
                if user_role_name is None or user_role_name == "SYSTEM":
                    raise NotFound(f"Unknown user: {subject.user_id}")
            if user_group_id is not None:
                if await session.get(models.UserGroup, user_group_id) is None:
                    raise NotFound(f"Unknown user group: {subject.user_group_id}")
            if user_role_id is not None:
                user_role_name = await session.scalar(
                    select(models.UserRole.name).where(models.UserRole.id == user_role_id)
                )
                if user_role_name is None or user_role_name == "SYSTEM":
                    raise NotFound(f"Unknown user role: {subject.user_role_id}")
            if await session.get(models.PermissionSet, permission_set_id) is None:
                raise NotFound(f"Unknown permission set: {input.permission_set_id}")
            if project_id is not None:
                project = await session.get(models.Project, project_id)
                if project is None or project.deleted_at is not None:
                    raise NotFound(f"Unknown project: {input.project_id}")
            access_policy = models.AccessPolicy(
                name=input.name or None,
                description=input.description or None,
                user_id=user_id,
                user_group_id=user_group_id,
                user_role_id=user_role_id,
                permission_set_id=permission_set_id,
                resource_type=input.resource_type.value,
                project_id=project_id,
            )
            session.add(access_policy)
            try:
                await session.flush()
            except (PostgreSQLIntegrityError, SQLiteIntegrityError):
                raise Conflict("An access policy with this name already exists")
        return AccessPolicyMutationPayload(node=to_gql_access_policy(access_policy))
