from typing import Optional

import strawberry
from strawberry import UNSET
from strawberry.relay import Connection, Node, NodeID
from strawberry.types import Info

from phoenix.db import models
from phoenix.server.api.context import Context
from phoenix.server.api.extensions import RequireForwardPaginationExtension
from phoenix.server.api.types.pagination import (
    ConnectionArgs,
    CursorString,
    connection_from_list,
)
from phoenix.server.api.types.User import User


@strawberry.type
class UserGroup(Node):
    """A group of users from one identity provider."""

    id: NodeID[int]
    db_record: strawberry.Private[Optional[models.UserGroup]] = None

    def __post_init__(self) -> None:
        if self.db_record and self.id != self.db_record.id:
            raise ValueError("UserGroup ID mismatch")

    @strawberry.field(description="The identity provider: local, ldap or oauth2:{idp_name}.")  # type: ignore[untyped-decorator]
    async def provider(self, info: Info[Context, None]) -> str:
        if self.db_record:
            return self.db_record.provider
        provider: str = await info.context.data_loaders.user_group_fields.load(
            (self.id, models.UserGroup.provider),
        )
        return provider

    @strawberry.field
    async def group_key(self, info: Info[Context, None]) -> str:
        if self.db_record:
            return self.db_record.group_key
        group_key: str = await info.context.data_loaders.user_group_fields.load(
            (self.id, models.UserGroup.group_key),
        )
        return group_key

    @strawberry.field
    async def display_name(self, info: Info[Context, None]) -> Optional[str]:
        if self.db_record:
            return self.db_record.display_name
        display_name: Optional[str] = await info.context.data_loaders.user_group_fields.load(
            (self.id, models.UserGroup.display_name),
        )
        return display_name

    @strawberry.field(description="How many users belong to the group.")  # type: ignore[untyped-decorator]
    async def member_count(self, info: Info[Context, None]) -> int:
        return await info.context.data_loaders.user_group_member_counts.load(self.id)

    @strawberry.field(
        description="The group's members, in the order they were created.",
        extensions=[RequireForwardPaginationExtension()],
    )  # type: ignore[untyped-decorator]
    async def members(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[User]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
        )
        member_ids = await info.context.data_loaders.user_group_member_ids.load(self.id)
        return connection_from_list(data=[User(id=user_id) for user_id in member_ids], args=args)

    @strawberry.field(description="How many access policies name the group as their subject.")  # type: ignore[untyped-decorator]
    async def access_policy_count(self, info: Info[Context, None]) -> int:
        return await info.context.data_loaders.user_group_access_policy_counts.load(self.id)


def to_gql_user_group(user_group: models.UserGroup) -> UserGroup:
    return UserGroup(id=user_group.id, db_record=user_group)
