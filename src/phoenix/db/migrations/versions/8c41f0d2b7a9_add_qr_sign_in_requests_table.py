"""add qr_sign_in_requests table

Revision ID: 8c41f0d2b7a9
Revises: 5d472ea4b4be
Create Date: 2026-12-08 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

_Integer = sa.Integer().with_variant(
    sa.BigInteger(),
    "postgresql",
)

# revision identifiers, used by Alembic.
revision: str = "8c41f0d2b7a9"
down_revision: Union[str, None] = "5d472ea4b4be"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "qr_sign_in_requests",
        sa.Column("id", _Integer, primary_key=True),
        sa.Column("code_hash", sa.String(), nullable=False),
        sa.Column(
            "user_id",
            _Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("previous_code_hash", sa.String(), nullable=True),
        sa.Column("claim_token_hash", sa.String(), nullable=True),
        sa.Column("confirmation_code", sa.String(), nullable=True),
        sa.Column("claimant_user_agent", sa.String(), nullable=True),
        sa.Column("claimant_ip_address", sa.String(), nullable=True),
        sa.Column(
            "oauth2_client_id",
            _Integer,
            sa.ForeignKey("oauth2_clients.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("approved_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sqlite_autoincrement=True,
    )
    op.create_index(
        "ix_qr_sign_in_requests_code_hash",
        "qr_sign_in_requests",
        ["code_hash"],
        unique=True,
    )
    op.create_index(
        "ix_qr_sign_in_requests_previous_code_hash",
        "qr_sign_in_requests",
        ["previous_code_hash"],
    )
    op.create_index(
        "ix_qr_sign_in_requests_claim_token_hash",
        "qr_sign_in_requests",
        ["claim_token_hash"],
        unique=True,
    )
    op.create_index("ix_qr_sign_in_requests_user_id", "qr_sign_in_requests", ["user_id"])
    op.create_index(
        "ix_qr_sign_in_requests_oauth2_client_id",
        "qr_sign_in_requests",
        ["oauth2_client_id"],
    )
    op.create_index("ix_qr_sign_in_requests_expires_at", "qr_sign_in_requests", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_qr_sign_in_requests_expires_at", table_name="qr_sign_in_requests")
    op.drop_index("ix_qr_sign_in_requests_oauth2_client_id", table_name="qr_sign_in_requests")
    op.drop_index("ix_qr_sign_in_requests_user_id", table_name="qr_sign_in_requests")
    op.drop_index("ix_qr_sign_in_requests_claim_token_hash", table_name="qr_sign_in_requests")
    op.drop_index("ix_qr_sign_in_requests_previous_code_hash", table_name="qr_sign_in_requests")
    op.drop_index("ix_qr_sign_in_requests_code_hash", table_name="qr_sign_in_requests")
    op.drop_table("qr_sign_in_requests")
