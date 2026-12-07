"""start high-volume table ids just above the INT4 minimum

Revision ID: 8bdef5900d66
Revises: e724eb2ee5cf
Create Date: 2026-12-07 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "8bdef5900d66"
down_revision: Union[str, None] = "e724eb2ee5cf"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The INT4 tables that grow with span ingestion. Tables already BIGINT on PostgreSQL need
# nothing, and projects keeps its sequence because the init migration seeds the default
# project, which new projects must stay above.
_TABLES = (
    "traces",
    "spans",
    "span_annotations",
    "trace_annotations",
    "document_annotations",
    "project_sessions",
)
# One above the INT4 minimum, which SPAN_ROWID_FLOOR reserves as a bound below every span id.
_FIRST_ID = -2147483647


def _unused_sequence_names(connection: sa.Connection) -> list[str]:
    """The id sequences of empty tables in _TABLES that have never handed out an id."""
    sequence_names: list[str] = []
    for table in _TABLES:
        sequence_name = connection.scalar(
            sa.text("SELECT pg_get_serial_sequence(:table, 'id')"), {"table": table}
        )
        if not isinstance(sequence_name, str):
            continue
        # pg_get_serial_sequence returns the name schema-qualified and quoted where needed.
        is_called = connection.scalar(sa.text(f"SELECT is_called FROM {sequence_name}"))
        is_empty = connection.scalar(sa.text(f"SELECT NOT EXISTS (SELECT 1 FROM {table})"))
        if is_called is False and is_empty is True:
            sequence_names.append(sequence_name)
    return sequence_names


def upgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    for sequence_name in _unused_sequence_names(connection):
        op.execute(
            f"ALTER SEQUENCE {sequence_name} MINVALUE {_FIRST_ID} START WITH {_FIRST_ID} RESTART"
        )


def downgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    # A sequence that has handed out ids keeps its range: it may already hold negative ids.
    for sequence_name in _unused_sequence_names(connection):
        op.execute(f"ALTER SEQUENCE {sequence_name} MINVALUE 1 START WITH 1 RESTART")
