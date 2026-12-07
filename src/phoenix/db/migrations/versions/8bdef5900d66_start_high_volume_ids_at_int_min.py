"""start high-volume table ids at the INT4 minimum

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

_TABLES = (
    "traces",
    "spans",
    "span_annotations",
    "trace_annotations",
    "document_annotations",
    "project_sessions",
    "dataset_examples",
    "dataset_example_revisions",
    "experiment_runs",
    "experiment_run_annotations",
)
_INT4_MIN_PLUS_ONE = -2147483647


def _unused_sequence_names() -> list[str]:
    """The id sequences, of the tables above, that have not handed out an id."""
    connection = op.get_bind()
    sequence_names: list[str] = []
    for table in _TABLES:
        # pg_get_serial_sequence returns the name schema-qualified and quoted where needed.
        sequence_name = connection.scalar(
            sa.text(f"SELECT pg_get_serial_sequence('{table}', 'id')")
        )
        if sequence_name is None:
            continue
        if not connection.scalar(sa.text(f"SELECT is_called FROM {sequence_name}")):
            sequence_names.append(sequence_name)
    return sequence_names


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for sequence_name in _unused_sequence_names():
        op.execute(
            f"ALTER SEQUENCE {sequence_name} MINVALUE {_INT4_MIN_PLUS_ONE} "
            f"RESTART WITH {_INT4_MIN_PLUS_ONE}"
        )


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    # A sequence that has handed out ids keeps its range: it may already hold negative ids.
    for sequence_name in _unused_sequence_names():
        op.execute(f"ALTER SEQUENCE {sequence_name} MINVALUE 1 RESTART WITH 1")
