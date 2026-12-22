"""Project policy predicates for authenticated users."""

from sqlalchemy import ColumnElement, or_, select

from phoenix.db import models


def project_access_filter(
    *, user_id: int, permission: models.AccessPermission
) -> ColumnElement[bool]:
    """Match projects with at least one applicable grant containing the requested permission."""
    policy = models.AccessPolicy
    membership = models.UserGroupMembership
    item = models.PermissionSetItem
    resource_attribute = models.ResourceAttribute
    group_ids = select(membership.user_group_id).where(membership.user_id == user_id)

    matches_user_id = or_(policy.user_id.is_(None), policy.user_id == models.User.id)
    matches_user_role_id = or_(
        policy.user_role_id.is_(None), policy.user_role_id == models.User.user_role_id
    )
    matches_user_group_id = or_(policy.user_group_id.is_(None), policy.user_group_id.in_(group_ids))
    matches_project_id = or_(policy.project_id.is_(None), policy.project_id == models.Project.id)
    matches_resource_attribute_value = (
        select(resource_attribute.id)
        .where(
            resource_attribute.resource_type == models.Project.__tablename__,
            resource_attribute.project_id == models.Project.id,
            resource_attribute.key == policy.resource_attribute_key,
            resource_attribute.value == policy.resource_attribute_value,
        )
        .correlate(models.Project, policy)
        .exists()
    )
    return (
        select(policy.id)
        .join(item, item.permission_set_id == policy.permission_set_id)
        .join(models.User, models.User.id == user_id)
        .where(
            policy.resource_type == models.Project.__tablename__,
            item.permission == permission,
            matches_user_id,
            matches_user_role_id,
            matches_user_group_id,
            matches_project_id,
            # Dynamic filters must never fall through to a type-wide grant.
            policy.subject_type.is_(None),
            or_(policy.resource_attribute_key.is_(None), matches_resource_attribute_value),
        )
        .correlate(models.Project)
        .exists()
    )
