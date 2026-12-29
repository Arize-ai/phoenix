"""add access policies

Revision ID: 8522ce3532c1
Revises: 0ac7174be711
Create Date: 2026-12-22 16:48:29.939437

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "8522ce3532c1"
down_revision: Union[str, None] = "0ac7174be711"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_BUILT_IN_PERMISSION_SETS: dict[str, tuple[str, ...]] = {
    "Resource Viewer": ("read",),
    "Resource Editor": ("read", "write"),
}


def _is_trimmed_and_non_empty(column_name: str) -> str:
    return f"{column_name} = trim({column_name}) AND {column_name} <> ''"


def _quote_values(values: Sequence[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def upgrade() -> None:
    op.create_table(
        "user_groups",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("provider", sa.String, nullable=False),
        sa.Column("group_key", sa.String, nullable=False),
        sa.Column("display_name", sa.String, nullable=True),
        sa.UniqueConstraint("provider", "group_key"),
        # substr, not LIKE: SQLite's LIKE ignores ASCII case, which would admit 'OAUTH2:x'.
        sa.CheckConstraint(
            "provider IN ('local', 'ldap') "
            "OR (substr(provider, 1, 7) = 'oauth2:' AND length(provider) > 7)",
            name="valid_provider",
        ),
        sa.CheckConstraint(_is_trimmed_and_non_empty("provider"), name="trimmed_provider"),
        sa.CheckConstraint(_is_trimmed_and_non_empty("group_key"), name="valid_group_key"),
        sa.CheckConstraint(
            _is_trimmed_and_non_empty("display_name"),
            name="valid_display_name",
        ),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "user_group_memberships",
        sa.Column(
            "user_group_id",
            sa.Integer,
            sa.ForeignKey("user_groups.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.PrimaryKeyConstraint("user_group_id", "user_id"),
    )
    op.create_table(
        "user_group_attributes",
        sa.Column(
            "user_group_id",
            sa.Integer,
            sa.ForeignKey("user_groups.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("key", sa.String, nullable=False),
        sa.Column("value", sa.String, nullable=False),
        sa.PrimaryKeyConstraint("user_group_id", "key", "value"),
        sa.CheckConstraint(_is_trimmed_and_non_empty("key"), name="valid_key"),
        sa.CheckConstraint(_is_trimmed_and_non_empty("value"), name="valid_value"),
    )
    op.create_table(
        "user_attributes",
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("key", sa.String, nullable=False),
        sa.Column("value", sa.String, nullable=False),
        sa.PrimaryKeyConstraint("user_id", "key", "value"),
        sa.CheckConstraint(_is_trimmed_and_non_empty("key"), name="valid_key"),
        sa.CheckConstraint(_is_trimmed_and_non_empty("value"), name="valid_value"),
    )
    op.create_table(
        "permission_sets",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False, unique=True),
        sa.Column("is_built_in", sa.Boolean, nullable=False),
        sa.CheckConstraint(_is_trimmed_and_non_empty("name"), name="valid_name"),
        # Built-in sets can't be renamed, and custom sets can't take a built-in name.
        sa.CheckConstraint(
            f"is_built_in = (name IN ({_quote_values(list(_BUILT_IN_PERMISSION_SETS))}))",
            name="built_in_names",
        ),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "permission_set_items",
        sa.Column(
            "permission_set_id",
            sa.Integer,
            sa.ForeignKey("permission_sets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("permission", sa.String, nullable=False),
        sa.PrimaryKeyConstraint("permission_set_id", "permission"),
        sa.CheckConstraint(
            "permission IN ('read', 'write', 'manage_access')",
            name="valid_permission",
        ),
    )
    op.create_table(
        "resource_attributes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("resource_type", sa.String, nullable=False),
        sa.Column(
            "project_id",
            sa.Integer,
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("key", sa.String, nullable=False),
        sa.Column("value", sa.String, nullable=False),
        sa.Column(
            "created_by",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("project_id", "key", "value"),
        sa.CheckConstraint("resource_type IN ('projects')", name="valid_resource_type"),
        sa.CheckConstraint(
            "(resource_type = 'projects') = (project_id IS NOT NULL)",
            name="project_id_matches_resource_type",
        ),
        sa.CheckConstraint(_is_trimmed_and_non_empty("key"), name="valid_key"),
        sa.CheckConstraint(_is_trimmed_and_non_empty("value"), name="valid_value"),
        sqlite_autoincrement=True,
    )
    op.create_index(
        "ix_resource_attributes_resource_type_key_value",
        "resource_attributes",
        ["resource_type", "key", "value"],
    )
    op.create_table(
        "access_policies",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "user_group_id",
            sa.Integer,
            sa.ForeignKey("user_groups.id", ondelete="CASCADE"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "user_role_id",
            sa.Integer,
            sa.ForeignKey("user_roles.id", ondelete="CASCADE"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "permission_set_id",
            sa.Integer,
            sa.ForeignKey("permission_sets.id", ondelete="RESTRICT"),
            nullable=False,
            index=True,
        ),
        sa.Column("resource_type", sa.String, nullable=False),
        sa.Column("scope", sa.String, nullable=False),
        sa.Column(
            "project_id",
            sa.Integer,
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=True,
            index=True,
        ),
        sa.CheckConstraint(
            "(user_group_id IS NULL OR (user_id IS NULL AND user_role_id IS NULL))"
            " AND (user_id IS NULL OR user_role_id IS NULL)",
            name="at_most_one_subject",
        ),
        sa.CheckConstraint("resource_type IN ('projects')", name="valid_resource_type"),
        sa.CheckConstraint(
            "resource_type = 'projects' OR project_id IS NULL",
            name="project_id_matches_resource_type",
        ),
        sa.CheckConstraint("scope IN ('all', 'resource', 'conditions')", name="valid_scope"),
        sa.CheckConstraint(
            "(scope = 'resource') = (project_id IS NOT NULL)",
            name="resource_scope_has_resource_id",
        ),
        sqlite_autoincrement=True,
    )
    # NULLs are distinct in a plain unique constraint, so duplicate grants are caught on
    # COALESCEd expressions. Ids start at 1, so 0 can't collide with a real id. Policies
    # scoped by conditions differ only in rows of access_policy_conditions, so they are
    # deduplicated by the application instead.
    op.create_index(
        "ix_access_policies_unique_grant",
        "access_policies",
        [
            sa.text("coalesce(user_group_id, 0)"),
            sa.text("coalesce(user_id, 0)"),
            sa.text("coalesce(user_role_id, 0)"),
            sa.text("permission_set_id"),
            sa.text("resource_type"),
            sa.text("coalesce(project_id, 0)"),
        ],
        unique=True,
        postgresql_where=sa.text("scope <> 'conditions'"),
        sqlite_where=sa.text("scope <> 'conditions'"),
    )
    op.create_table(
        "access_policy_conditions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "access_policy_id",
            sa.Integer,
            sa.ForeignKey("access_policies.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("resource_attribute_key", sa.String, nullable=False),
        sa.Column("resource_attribute_value", sa.String, nullable=True),
        sa.Column("subject_type", sa.String, nullable=True),
        sa.Column("subject_attribute_key", sa.String, nullable=True),
        sa.Column("operator", sa.String, nullable=True),
        sa.CheckConstraint(
            "(resource_attribute_value IS NOT NULL"
            " AND subject_type IS NULL AND subject_attribute_key IS NULL AND operator IS NULL)"
            " OR (resource_attribute_value IS NULL"
            " AND subject_type IS NOT NULL AND subject_attribute_key IS NOT NULL"
            " AND operator IS NOT NULL)",
            name="fixed_or_dynamic_condition",
        ),
        sa.CheckConstraint("subject_type IN ('user', 'group')", name="valid_subject_type"),
        sa.CheckConstraint("operator IN ('equals', 'intersects')", name="valid_operator"),
        sa.CheckConstraint(
            _is_trimmed_and_non_empty("resource_attribute_key"),
            name="valid_resource_attribute_key",
        ),
        sa.CheckConstraint(
            _is_trimmed_and_non_empty("resource_attribute_value"),
            name="valid_resource_attribute_value",
        ),
        sa.CheckConstraint(
            _is_trimmed_and_non_empty("subject_attribute_key"),
            name="valid_subject_attribute_key",
        ),
        sqlite_autoincrement=True,
    )
    op.create_index(
        "ix_access_policy_conditions_unique_condition",
        "access_policy_conditions",
        [
            sa.text("access_policy_id"),
            sa.text("resource_attribute_key"),
            sa.text("coalesce(resource_attribute_value, '')"),
            sa.text("coalesce(subject_type, '')"),
            sa.text("coalesce(subject_attribute_key, '')"),
            sa.text("coalesce(operator, '')"),
        ],
        unique=True,
    )

    permission_sets = sa.table(
        "permission_sets",
        sa.column("name", sa.String),
        sa.column("is_built_in", sa.Boolean),
    )
    op.execute(
        permission_sets.insert().values(
            [{"name": name, "is_built_in": True} for name in _BUILT_IN_PERMISSION_SETS]
        )
    )
    for name, permissions in _BUILT_IN_PERMISSION_SETS.items():
        for permission in permissions:
            op.execute(
                sa.text(
                    "INSERT INTO permission_set_items (permission_set_id, permission) "
                    "SELECT id, :permission FROM permission_sets WHERE name = :name"
                ).bindparams(permission=permission, name=name)
            )


def downgrade() -> None:
    op.drop_table("access_policy_conditions")
    op.drop_table("access_policies")
    op.drop_table("resource_attributes")
    op.drop_table("permission_set_items")
    op.drop_table("permission_sets")
    op.drop_table("user_attributes")
    op.drop_table("user_group_attributes")
    op.drop_table("user_group_memberships")
    op.drop_table("user_groups")
