"""widen span, trace and document annotation ids to BIGINT

Revision ID: 0ac7174be711
Revises: 8bdef5900d66
Create Date: 2026-12-07 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0ac7174be711"
down_revision: Union[str, None] = "8bdef5900d66"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Online evals write a row here for every evaluator run on a span, trace or document, so these
# can outgrow spans. No column references their ids, so only the primary key and its sequence
# change. SQLite rowids are already 64-bit.
_TABLES = ("span_annotations", "trace_annotations", "document_annotations")


def _sequence_name(connection: sa.Connection, table: str) -> str:
    """The table's id sequence, schema-qualified and quoted where needed."""
    sequence_name = connection.scalar(
        sa.text("SELECT pg_get_serial_sequence(:table, 'id')"), {"table": table}
    )
    assert isinstance(sequence_name, str)
    return sequence_name


def upgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    for table in _TABLES:
        op.execute(f"ALTER TABLE {table} ALTER COLUMN id TYPE BIGINT")
        # A serial column's sequence is typed integer, capping it at 2^31 - 1 whatever the column.
        op.execute(f"ALTER SEQUENCE {_sequence_name(connection, table)} AS BIGINT")


def downgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    for table in _TABLES:
        op.execute(f"ALTER SEQUENCE {_sequence_name(connection, table)} AS INTEGER")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN id TYPE INTEGER")
