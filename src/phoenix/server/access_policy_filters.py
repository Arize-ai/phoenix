"""Project policy predicates for authenticated users."""

from typing import Optional

from sqlalchemy import ColumnElement, Select, and_, false, or_, select, true
from sqlalchemy.orm import InstrumentedAttribute
from starlette.requests import HTTPConnection

from phoenix.db import models
from phoenix.server.bearer_auth import PhoenixUser


def authorized_project_filter(
    *,
    connection: HTTPConnection,
    authentication_enabled: bool,
    permission: models.AccessPermission,
) -> ColumnElement[bool]:
    """Match projects the requester holds the permission on, or all projects without auth."""
    if not authentication_enabled:
        return true()
    if not isinstance(user := connection.user, PhoenixUser):
        return false()
    return project_access_filter(user_id=int(user.identity), permission=permission)


def project_access_filter(
    *, user_id: int, permission: models.AccessPermission
) -> ColumnElement[bool]:
    """Match projects with at least one applicable grant containing the requested permission."""
    return _access_filter(
        user_id=user_id,
        permission=permission,
        resource_model=models.Project,
        policy_resource_id=models.AccessPolicy.project_id,
        attribute_resource_id=models.ResourceAttribute.project_id,
    )


def _access_filter(
    *,
    user_id: int,
    permission: models.AccessPermission,
    resource_model: type[models.HasId],
    policy_resource_id: InstrumentedAttribute[Optional[int]],
    attribute_resource_id: InstrumentedAttribute[Optional[int]],
) -> ColumnElement[bool]:
    policy = models.AccessPolicy
    membership = models.UserGroupMembership
    item = models.PermissionSetItem
    group_ids = select(membership.user_group_id).where(membership.user_id == user_id)

    matches_user_id = or_(policy.user_id.is_(None), policy.user_id == models.User.id)
    matches_user_role_id = or_(
        policy.user_role_id.is_(None), policy.user_role_id == models.User.user_role_id
    )
    matches_user_group_id = or_(policy.user_group_id.is_(None), policy.user_group_id.in_(group_ids))
    matches_permission = item.permission == permission
    matches_resource_type = policy.resource_type == resource_model.__tablename__
    matches_resource_id = or_(policy_resource_id.is_(None), policy_resource_id == resource_model.id)
    matches_attribute_filter = _matches_attribute_filter(
        user_id=user_id, resource_model=resource_model, attribute_resource_id=attribute_resource_id
    )
    return (
        select(policy.id)
        .join(item, item.permission_set_id == policy.permission_set_id)
        .join(models.User, models.User.id == user_id)
        .where(
            matches_resource_type,
            matches_permission,
            matches_user_id,
            matches_user_role_id,
            matches_user_group_id,
            matches_resource_id,
            matches_attribute_filter,
        )
        .correlate(resource_model)
        .exists()
    )


def _matches_attribute_filter(
    *,
    user_id: int,
    resource_model: type[models.HasId],
    attribute_resource_id: InstrumentedAttribute[Optional[int]],
) -> ColumnElement[bool]:
    resource_attribute_values = _select_resource_attribute_values(
        resource_model=resource_model, attribute_resource_id=attribute_resource_id
    )
    has_no_attribute_filter = models.AccessPolicy.resource_attribute_key.is_(None)
    matches_fixed_resource_attribute_value = _matches_fixed_resource_attribute_value(
        resource_attribute_values=resource_attribute_values
    )
    matches_user_attributes = _matches_user_attributes(
        user_id=user_id, resource_attribute_values=resource_attribute_values
    )
    matches_user_group_attributes = _matches_user_group_attributes(
        user_id=user_id,
        resource_model=resource_model,
        resource_attribute_values=resource_attribute_values,
    )
    return or_(
        has_no_attribute_filter,
        matches_fixed_resource_attribute_value,
        matches_user_attributes,
        matches_user_group_attributes,
    )


def _select_resource_attribute_values(
    *,
    resource_model: type[models.HasId],
    attribute_resource_id: InstrumentedAttribute[Optional[int]],
) -> Select[str]:
    policy = models.AccessPolicy
    resource_attribute = models.ResourceAttribute
    matches_resource_type = resource_attribute.resource_type == resource_model.__tablename__
    matches_resource_id = attribute_resource_id == resource_model.id
    matches_attribute_key = resource_attribute.key == policy.resource_attribute_key
    return (
        select(resource_attribute.value)
        .where(matches_resource_type, matches_resource_id, matches_attribute_key)
        .correlate(resource_model, policy)
    )


def _matches_fixed_resource_attribute_value(
    *, resource_attribute_values: Select[str]
) -> ColumnElement[bool]:
    policy = models.AccessPolicy
    return resource_attribute_values.where(
        models.ResourceAttribute.value == policy.resource_attribute_value
    ).exists()


def _matches_user_attributes(
    *, user_id: int, resource_attribute_values: Select[str]
) -> ColumnElement[bool]:
    policy = models.AccessPolicy
    is_user_subject = policy.subject_type == "user"
    matches_user_id = models.UserAttribute.user_id == user_id
    matches_subject_attribute_key = models.UserAttribute.key == policy.subject_attribute_key
    user_attribute_values = (
        select(models.UserAttribute.value)
        .where(matches_user_id, matches_subject_attribute_key)
        .correlate(policy)
    )
    return and_(
        is_user_subject,
        _matches_attribute_values(
            subject_attribute_values=user_attribute_values,
            resource_attribute_values=resource_attribute_values,
        ),
    )


def _matches_user_group_attributes(
    *, user_id: int, resource_model: type[models.HasId], resource_attribute_values: Select[str]
) -> ColumnElement[bool]:
    policy = models.AccessPolicy
    membership = models.UserGroupMembership
    user_group_attribute = models.UserGroupAttribute
    is_user_group_subject = policy.subject_type == "group"

    matches_user_group_id = user_group_attribute.user_group_id == membership.user_group_id
    matches_subject_attribute_key = user_group_attribute.key == policy.subject_attribute_key
    user_group_attribute_values = (
        select(user_group_attribute.value)
        .where(matches_user_group_id, matches_subject_attribute_key)
        .correlate(policy, membership)
    )

    matches_user_id = membership.user_id == user_id
    # A grant scoped to one group cannot borrow attributes from another membership.
    matches_policy_user_group = or_(
        policy.user_group_id.is_(None), policy.user_group_id == membership.user_group_id
    )
    matches_attribute_values = _matches_attribute_values(
        subject_attribute_values=user_group_attribute_values,
        resource_attribute_values=resource_attribute_values,
    )
    has_matching_membership = (
        select(membership.user_group_id)
        .where(matches_user_id, matches_policy_user_group, matches_attribute_values)
        .correlate(policy, resource_model)
        .exists()
    )
    return and_(is_user_group_subject, has_matching_membership)


def _matches_attribute_values(
    *, subject_attribute_values: Select[str], resource_attribute_values: Select[str]
) -> ColumnElement[bool]:
    """Require a shared value even for equality so two missing attributes never grant access."""
    operator = models.AccessPolicy.operator
    has_shared_value = subject_attribute_values.intersect(resource_attribute_values).exists()
    has_subject_only_values = subject_attribute_values.except_(resource_attribute_values).exists()
    has_resource_only_values = resource_attribute_values.except_(subject_attribute_values).exists()
    matches_exactly = and_(~has_subject_only_values, ~has_resource_only_values)
    allows_partial_match = operator == "intersects"
    requires_exact_match = operator == "equals"
    return and_(
        has_shared_value,
        or_(allows_partial_match, and_(requires_exact_match, matches_exactly)),
    )
