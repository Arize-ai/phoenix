"""add automations tables

Revision ID: 051810d8f8f8
Revises: 0ac7174be711
Create Date: 2026-12-17 15:28:23.195895

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

_Integer = sa.Integer().with_variant(
    sa.BigInteger(),
    "postgresql",
)

# revision identifiers, used by Alembic.
revision: str = "051810d8f8f8"
down_revision: Union[str, None] = "0ac7174be711"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agents",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("description", sa.String, nullable=True),
        sa.Column("type", sa.String, nullable=False),
        sa.Column("instructions", sa.String, nullable=False),
        sa.Column("model_provider", sa.String, nullable=False),
        sa.Column("model_name", sa.String, nullable=False),
        sa.Column(
            "custom_provider_id",
            _Integer,
            sa.ForeignKey("generative_model_custom_providers.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("effort_level", sa.String, nullable=True),
        sa.Column("read_only", sa.Boolean, nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
        ),
        sa.CheckConstraint("type IN ('PIXIE')", name="valid_type"),
        sa.CheckConstraint(
            "effort_level IS NULL OR effort_level IN ('LOW', 'MEDIUM', 'HIGH')",
            name="valid_effort_level",
        ),
        sqlite_autoincrement=True,
    )

    op.create_table(
        "automations",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column(
            "agent_id",
            _Integer,
            sa.ForeignKey("agents.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "project_id",
            _Integer,
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "user_id",
            _Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
            index=True,
        ),
        sa.Column("cron_expression", sa.String, nullable=False),
        sa.Column("timezone", sa.String, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("reuse_session", sa.Boolean, nullable=False),
        sa.Column("webhook_url", sa.String, nullable=True),
        sa.Column("timeout_seconds", sa.Integer, nullable=False),
        sa.Column("next_run_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
        ),
        sa.CheckConstraint("timeout_seconds > 0", name="positive_timeout_seconds"),
        sqlite_autoincrement=True,
    )
    op.create_index(
        "ix_automations_enabled_next_run_at",
        "automations",
        ["next_run_at"],
        postgresql_where=sa.text("enabled IS TRUE"),
        sqlite_where=sa.text("enabled IS TRUE"),
    )

    op.create_table(
        "automation_runs",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column(
            "automation_id",
            _Integer,
            sa.ForeignKey("automations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "agent_session_id",
            _Integer,
            sa.ForeignKey("agent_sessions.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("triggered_by", sa.String, nullable=False),
        sa.Column("summary", sa.String, nullable=True),
        sa.Column("error", sa.String, nullable=True),
        sa.Column("trace_id", sa.String, nullable=True),
        sa.Column(
            "started_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("finished_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('RUNNING', 'SUCCEEDED', 'FAILED', 'TIMED_OUT')",
            name="valid_status",
        ),
        sa.CheckConstraint(
            "triggered_by IN ('SCHEDULE', 'MANUAL')",
            name="valid_triggered_by",
        ),
        sqlite_autoincrement=True,
    )
    op.create_index(
        "ix_automation_runs_automation_id_id",
        "automation_runs",
        ["automation_id", sa.column("id").desc()],
    )
    op.create_index(
        "ix_automation_runs_one_running_per_automation",
        "automation_runs",
        ["automation_id"],
        unique=True,
        postgresql_where=sa.text("status = 'RUNNING'"),
        sqlite_where=sa.text("status = 'RUNNING'"),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_automation_runs_one_running_per_automation",
        table_name="automation_runs",
    )
    op.drop_index("ix_automation_runs_automation_id_id", table_name="automation_runs")
    op.drop_table("automation_runs")
    op.drop_index("ix_automations_enabled_next_run_at", table_name="automations")
    op.drop_table("automations")
    op.drop_table("agents")
