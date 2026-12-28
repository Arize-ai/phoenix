"""add destinations, destination event types, the event log, deliveries and delivery attempts

Revision ID: 844bf234cccf
Revises: 0ac7174be711
Create Date: 2026-12-23 12:00:00.000000

"""

from typing import Literal, Sequence, Union

import sqlalchemy as sa
from alembic import op
from typing_extensions import TypeAlias, assert_never

revision: str = "844bf234cccf"
down_revision: Union[str, None] = "0ac7174be711"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_Integer = sa.Integer().with_variant(
    sa.BigInteger(),
    "postgresql",
)

_DialectName: TypeAlias = Literal["postgresql", "sqlite"]
_UUID_GLOB = "-".join("[0-9a-fA-F]" * length for length in (8, 4, 4, 4, 12))
_UUID_REGEX = "^{}$".format("-".join(f"[0-9a-fA-F]{{{length}}}" for length in (8, 4, 4, 4, 12)))


def _bind_dialect_name() -> _DialectName:
    dialect_name = op.get_bind().dialect.name
    if dialect_name == "postgresql":
        return "postgresql"
    elif dialect_name == "sqlite":
        return "sqlite"
    raise RuntimeError(f"Unsupported SQL dialect: {dialect_name}")


def _uuid_format_check(column_name: str, dialect_name: _DialectName) -> str:
    if dialect_name == "postgresql":
        return f"{column_name} ~ '{_UUID_REGEX}'"
    elif dialect_name == "sqlite":
        return f"{column_name} GLOB '{_UUID_GLOB}'"
    assert_never(dialect_name)


def upgrade() -> None:
    op.create_table(
        "destinations",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False, unique=True),
        sa.Column("type", sa.String, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("config", sa.LargeBinary, nullable=False),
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
            sa.ForeignKey("destinations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String, nullable=False, index=True),
        sa.UniqueConstraint("destination_id", "event_type"),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "event_log",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column(
            "event_id",
            sa.String,
            sa.CheckConstraint(
                _uuid_format_check("event_id", _bind_dialect_name()),
                name="valid_event_id",
            ),
            nullable=False,
            unique=True,
        ),
        sa.Column("type", sa.String, nullable=False),
        sa.Column("payload", sa.String, nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "deliveries",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column(
            "event_log_id",
            _Integer,
            sa.ForeignKey("event_log.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "destination_id",
            _Integer,
            sa.ForeignKey("destinations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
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
        sa.Column("next_attempt_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("event_log_id", "destination_id"),
        sqlite_autoincrement=True,
    )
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
    op.drop_table("event_log")
    op.drop_table("destination_event_types")
    op.drop_table("destinations")
