from enum import Enum
from typing import Optional

import strawberry
from strawberry.relay import Node, NodeID
from strawberry.types import Info

from phoenix.db import models
from phoenix.server.api.context import Context


@strawberry.enum
class AccessPermission(Enum):
    READ = "read"
    WRITE = "write"
    MANAGE_ACCESS = "manage_access"


@strawberry.type
class PermissionSet(Node):
    """A named set of permissions that an access policy grants."""

    id: NodeID[int]
    db_record: strawberry.Private[Optional[models.PermissionSet]] = None

    def __post_init__(self) -> None:
        if self.db_record and self.id != self.db_record.id:
            raise ValueError("PermissionSet ID mismatch")

    @strawberry.field
    async def name(self, info: Info[Context, None]) -> str:
        if self.db_record:
            return self.db_record.name
        name: str = await info.context.data_loaders.permission_set_fields.load(
            (self.id, models.PermissionSet.name),
        )
        return name

    @strawberry.field
    async def is_built_in(self, info: Info[Context, None]) -> bool:
        if self.db_record:
            return self.db_record.is_built_in
        is_built_in: bool = await info.context.data_loaders.permission_set_fields.load(
            (self.id, models.PermissionSet.is_built_in),
        )
        return is_built_in

    @strawberry.field
    async def permissions(self, info: Info[Context, None]) -> list[AccessPermission]:
        permissions = await info.context.data_loaders.permissions_by_permission_set.load(self.id)
        return [AccessPermission(permission) for permission in permissions]


def to_gql_permission_set(permission_set: models.PermissionSet) -> PermissionSet:
    """Convert an ORM permission set to a GraphQL permission set."""
    return PermissionSet(id=permission_set.id, db_record=permission_set)
