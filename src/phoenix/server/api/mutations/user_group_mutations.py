"""Mutations that create, change and delete Phoenix-managed (local) user groups."""

from typing import Optional

import strawberry
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from strawberry import UNSET
from strawberry.relay import GlobalID
from strawberry.types import Info

from phoenix.db import models
from phoenix.server.api.auth import IsAdmin, IsLocked, IsNotReadOnly, IsNotViewer
from phoenix.server.api.context import Context
from phoenix.server.api.exceptions import BadRequest, Conflict, NotFound
from phoenix.server.api.queries import Query
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.User import User
from phoenix.server.api.types.UserGroup import UserGroup, to_gql_user_group

LOCAL_PROVIDER = "local"


def _parse_display_name(display_name: str) -> str:
    display_name = display_name.strip()
    if not display_name:
        raise BadRequest("Name cannot be empty")
    return display_name


@strawberry.input
class CreateUserGroupInput:
    display_name: str
    member_ids: list[GlobalID] = strawberry.field(default_factory=list)

    def __post_init__(self) -> None:
        self.display_name = _parse_display_name(self.display_name)


@strawberry.input
class PatchUserGroupInput:
    id: GlobalID
    display_name: Optional[str] = UNSET
    add_member_ids: list[GlobalID] = strawberry.field(default_factory=list)
    remove_member_ids: list[GlobalID] = strawberry.field(default_factory=list)

    def __post_init__(self) -> None:
        if isinstance(self.display_name, str):
            self.display_name = _parse_display_name(self.display_name)


@strawberry.input
class DeleteUserGroupInput:
    id: GlobalID


@strawberry.type
class UserGroupMutationPayload:
    query: Query = strawberry.field(default_factory=Query)
    node: UserGroup


@strawberry.type
class DeleteUserGroupPayload:
    query: Query = strawberry.field(default_factory=Query)
    id: GlobalID


def _to_user_ids(user_gids: list[GlobalID]) -> set[int]:
    return {from_global_id_with_expected_type(user_gid, User.__name__) for user_gid in user_gids}


async def _ensure_users_can_join(session: AsyncSession, user_ids: set[int]) -> None:
    if not user_ids:
        return
    found_ids = set(
        await session.scalars(
            select(models.User.id)
            .join(models.UserRole)
            .where(models.User.id.in_(user_ids))
            .where(models.UserRole.name != "SYSTEM")
        )
    )
    if missing_ids := user_ids - found_ids:
        raise NotFound(f"Unknown user: {GlobalID(User.__name__, str(min(missing_ids)))}")


async def _get_local_user_group(
    session: AsyncSession, user_group_gid: GlobalID
) -> models.UserGroup:
    user_group_id = from_global_id_with_expected_type(user_group_gid, UserGroup.__name__)
    user_group = await session.get(models.UserGroup, user_group_id)
    if user_group is None:
        raise NotFound(f"Unknown user group: {user_group_gid}")
    if user_group.provider != LOCAL_PROVIDER:
        raise BadRequest("Only groups managed in Phoenix can be changed")
    return user_group


@strawberry.type
class UserGroupMutationMixin:
    @strawberry.mutation(permission_classes=[IsNotReadOnly, IsNotViewer, IsAdmin, IsLocked])  # type: ignore
    async def create_user_group(
        self,
        info: Info[Context, None],
        input: CreateUserGroupInput,
    ) -> UserGroupMutationPayload:
        member_ids = _to_user_ids(input.member_ids)
        async with info.context.db() as session:
            await _ensure_users_can_join(session, member_ids)
            user_group = models.UserGroup(
                provider=LOCAL_PROVIDER,
                group_key=input.display_name,
                display_name=input.display_name,
            )
            session.add(user_group)
            try:
                await session.flush()
            except (PostgreSQLIntegrityError, SQLiteIntegrityError):
                raise Conflict("A group with this name already exists")
            session.add_all(
                models.UserGroupMembership(user_group_id=user_group.id, user_id=user_id)
                for user_id in member_ids
            )
        return UserGroupMutationPayload(node=to_gql_user_group(user_group))

    @strawberry.mutation(permission_classes=[IsNotReadOnly, IsNotViewer, IsAdmin, IsLocked])  # type: ignore
    async def patch_user_group(
        self,
        info: Info[Context, None],
        input: PatchUserGroupInput,
    ) -> UserGroupMutationPayload:
        add_member_ids = _to_user_ids(input.add_member_ids)
        remove_member_ids = _to_user_ids(input.remove_member_ids)
        if add_member_ids & remove_member_ids:
            raise BadRequest("A user cannot be both added to and removed from a group")
        async with info.context.db() as session:
            user_group = await _get_local_user_group(session, input.id)
            await _ensure_users_can_join(session, add_member_ids)
            if isinstance(input.display_name, str):
                user_group.display_name = input.display_name
            if remove_member_ids:
                await session.execute(
                    delete(models.UserGroupMembership)
                    .where(models.UserGroupMembership.user_group_id == user_group.id)
                    .where(models.UserGroupMembership.user_id.in_(remove_member_ids))
                )
            if add_member_ids:
                existing_member_ids = set(
                    await session.scalars(
                        select(models.UserGroupMembership.user_id)
                        .where(models.UserGroupMembership.user_group_id == user_group.id)
                        .where(models.UserGroupMembership.user_id.in_(add_member_ids))
                    )
                )
                session.add_all(
                    models.UserGroupMembership(user_group_id=user_group.id, user_id=user_id)
                    for user_id in add_member_ids - existing_member_ids
                )
            await session.flush()
        return UserGroupMutationPayload(node=to_gql_user_group(user_group))

    @strawberry.mutation(permission_classes=[IsNotReadOnly, IsNotViewer, IsAdmin, IsLocked])  # type: ignore
    async def delete_user_group(
        self,
        info: Info[Context, None],
        input: DeleteUserGroupInput,
    ) -> DeleteUserGroupPayload:
        async with info.context.db() as session:
            user_group = await _get_local_user_group(session, input.id)
            await session.delete(user_group)
        return DeleteUserGroupPayload(id=input.id)
