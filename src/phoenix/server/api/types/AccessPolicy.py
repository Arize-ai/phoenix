from enum import Enum
from typing import Annotated, Any, Optional, Union

import strawberry
from sqlalchemy.orm import InstrumentedAttribute
from strawberry.relay import Node, NodeID
from strawberry.types import Info

from phoenix.db import models
from phoenix.server.api.context import Context
from phoenix.server.api.types.PermissionSet import PermissionSet
from phoenix.server.api.types.Project import Project
from phoenix.server.api.types.User import User
from phoenix.server.api.types.UserGroup import UserGroup
from phoenix.server.api.types.UserRole import UserRole, to_gql_user_role


@strawberry.enum
class AccessResourceType(Enum):
    PROJECTS = "projects"


@strawberry.enum
class AccessPolicySubjectType(Enum):
    USER = "user"
    GROUP = "group"


@strawberry.enum
class AccessPolicyOperator(Enum):
    EQUALS = "equals"
    INTERSECTS = "intersects"


AccessPolicySubject = Annotated[
    Union[User, UserRole, UserGroup],
    strawberry.union("AccessPolicySubject"),
]


@strawberry.type
class AccessPolicyCondition:
    """A resource attribute that a resource must have for the policy to cover it.

    A fixed condition names the value. A dynamic condition compares the resource
    attribute to an attribute of the requesting user or of their groups.
    """

    resource_attribute_key: str
    resource_attribute_value: Optional[str]
    subject_type: Optional[AccessPolicySubjectType]
    subject_attribute_key: Optional[str]
    operator: Optional[AccessPolicyOperator]


@strawberry.type
class AccessPolicy(Node):
    """Grants a permission set on resources of one type to a user, role, group or everyone."""

    id: NodeID[int]
    db_record: strawberry.Private[Optional[models.AccessPolicy]] = None

    def __post_init__(self) -> None:
        if self.db_record and self.id != self.db_record.id:
            raise ValueError("AccessPolicy ID mismatch")

    async def _load_field(
        self,
        info: Info[Context, None],
        column: InstrumentedAttribute[Any],
    ) -> Any:
        if self.db_record:
            return getattr(self.db_record, column.key)
        return await info.context.data_loaders.access_policy_fields.load((self.id, column))

    @strawberry.field
    async def name(self, info: Info[Context, None]) -> Optional[str]:
        name: Optional[str] = await self._load_field(info, models.AccessPolicy.name)
        return name

    @strawberry.field
    async def description(self, info: Info[Context, None]) -> Optional[str]:
        description: Optional[str] = await self._load_field(info, models.AccessPolicy.description)
        return description

    @strawberry.field(description="Who the policy grants access to. Null means everyone.")  # type: ignore[untyped-decorator]
    async def subject(self, info: Info[Context, None]) -> Optional[AccessPolicySubject]:
        if user_id := await self._load_field(info, models.AccessPolicy.user_id):
            return User(id=user_id)
        if user_group_id := await self._load_field(info, models.AccessPolicy.user_group_id):
            return UserGroup(id=user_group_id)
        if user_role_id := await self._load_field(info, models.AccessPolicy.user_role_id):
            user_role = await info.context.data_loaders.user_roles.load(user_role_id)
            if user_role is None:
                raise ValueError(f"User role {user_role_id} not found")
            return to_gql_user_role(user_role)
        return None

    @strawberry.field
    async def permission_set(self, info: Info[Context, None]) -> PermissionSet:
        permission_set_id: int = await self._load_field(info, models.AccessPolicy.permission_set_id)
        return PermissionSet(id=permission_set_id)

    @strawberry.field
    async def resource_type(self, info: Info[Context, None]) -> AccessResourceType:
        return AccessResourceType(await self._load_field(info, models.AccessPolicy.resource_type))

    @strawberry.field(description="The one project the policy covers. Null means every project.")  # type: ignore[untyped-decorator]
    async def project(self, info: Info[Context, None]) -> Optional[Project]:
        project_id: Optional[int] = await self._load_field(info, models.AccessPolicy.project_id)
        return Project(id=project_id) if project_id is not None else None

    @strawberry.field(description="Conditions that narrow the resources the policy covers.")  # type: ignore[untyped-decorator]
    async def conditions(self, info: Info[Context, None]) -> list[AccessPolicyCondition]:
        conditions = await info.context.data_loaders.conditions_by_access_policy.load(self.id)
        return [
            AccessPolicyCondition(
                resource_attribute_key=condition.resource_attribute_key,
                resource_attribute_value=condition.resource_attribute_value,
                subject_type=(
                    AccessPolicySubjectType(condition.subject_type)
                    if condition.subject_type is not None
                    else None
                ),
                subject_attribute_key=condition.subject_attribute_key,
                operator=(
                    AccessPolicyOperator(condition.operator)
                    if condition.operator is not None
                    else None
                ),
            )
            for condition in conditions
        ]


def to_gql_access_policy(access_policy: models.AccessPolicy) -> AccessPolicy:
    """Convert an ORM access policy to a GraphQL access policy."""
    return AccessPolicy(id=access_policy.id, db_record=access_policy)
