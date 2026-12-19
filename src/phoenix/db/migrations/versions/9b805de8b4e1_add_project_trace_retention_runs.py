"""add project trace retention runs

Revision ID: 9b805de8b4e1
Revises: 0ac7174be711
Create Date: 2026-12-18 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "9b805de8b4e1"
down_revision: Union[str, None] = "0ac7174be711"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_Integer = sa.Integer().with_variant(
    sa.BigInteger(),
    "postgresql",
)


def upgrade() -> None:
    op.create_table(
        "project_trace_retention_runs",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column(
            "policy_id",
            sa.Integer,
            sa.ForeignKey("project_trace_retention_policies.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("ran_at", sa.TIMESTAMP(timezone=True), nullable=False, index=True),
        sa.Column("num_traces_deleted", sa.Integer, nullable=False),
        sa.Column("num_spans_deleted", sa.Integer, nullable=False),
        sqlite_autoincrement=True,
    )


def downgrade() -> None:
    op.drop_table("project_trace_retention_runs")
