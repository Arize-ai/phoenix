"""add event destinations, destination event types, events, deliveries and delivery attempts

Revision ID: 844bf234cccf
Revises: 0ac7174be711
Create Date: 2026-12-23 12:00:00.000000

"""

from typing import Any, Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy import JSON
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.compiler import compiles

revision: str = "844bf234cccf"
down_revision: Union[str, None] = "0ac7174be711"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_Integer = sa.Integer().with_variant(
    sa.BigInteger(),
    "postgresql",
)


class JSONB(JSON):
    __visit_name__ = "JSONB"


@compiles(JSONB, "sqlite")
def _(*args: Any, **kwargs: Any) -> str:
    return "JSONB"


JSON_ = JSON().with_variant(postgresql.JSONB(), "postgresql").with_variant(JSONB(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "event_destinations",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False, unique=True),
        sa.Column(
            "type",
            sa.String,
            sa.CheckConstraint("type IN ('webhook')", name="valid_type"),
            nullable=False,
        ),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("config", JSON_, nullable=False),
        sa.Column("secret", sa.LargeBinary, nullable=False),
        sa.Column(
            "user_id",
            _Integer,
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
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "destination_event_types",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column(
            "destination_id",
            _Integer,
            sa.ForeignKey("event_destinations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String, nullable=False),
        sa.UniqueConstraint("destination_id", "event_type"),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "events",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column("event_type", sa.String, nullable=False),
        sa.Column("payload", JSON, nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            index=True,
        ),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "deliveries",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column(
            "event_id",
            _Integer,
            sa.ForeignKey("events.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "destination_id",
            _Integer,
            sa.ForeignKey("event_destinations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String,
            sa.CheckConstraint(
                "status IN ('pending', 'delivered', 'failed')",
                name="valid_status",
            ),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("num_attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("next_attempt_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("event_id", "destination_id"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_deliveries_destination_id_id", "deliveries", ["destination_id", "id"])
    op.create_index(
        "ix_deliveries_pending_next_attempt_at",
        "deliveries",
        ["next_attempt_at"],
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )
    op.create_table(
        "delivery_attempts",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column(
            "delivery_id",
            _Integer,
            sa.ForeignKey("deliveries.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("started_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("duration_ms", sa.Integer, nullable=False),
        sa.Column("status_code", sa.Integer, nullable=True),
        sa.Column(
            "error_type",
            sa.String,
            sa.CheckConstraint(
                "error_type IN "
                "('timeout', 'connection_error', 'tls_error', 'blocked_address', 'http_error')",
                name="valid_error_type",
            ),
            nullable=True,
        ),
        sqlite_autoincrement=True,
    )


def downgrade() -> None:
    op.drop_table("delivery_attempts")
    op.drop_table("deliveries")
    op.drop_table("events")
    op.drop_table("destination_event_types")
    op.drop_table("event_destinations")
