"""declare annotation ids AUTOINCREMENT on SQLite

Revision ID: 438e9efc0025
Revises: e724eb2ee5cf
Create Date: 2026-12-07 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

revision: str = "438e9efc0025"
down_revision: Union[str, None] = "e724eb2ee5cf"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Without AUTOINCREMENT, SQLite hands the id of a deleted newest annotation to the next one, so
# an id a client still holds can resolve to a different annotation. PostgreSQL sequences never
# reuse ids.
_TABLES = (
    "span_annotations",
    "trace_annotations",
    "document_annotations",
    "project_session_annotations",
    "experiment_run_annotations",
)


def upgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        return
    for table in _TABLES:
        with op.batch_alter_table(
            table, recreate="always", table_kwargs={"sqlite_autoincrement": True}
        ):
            pass


def downgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        return
    for table in _TABLES:
        with op.batch_alter_table(table, recreate="always"):
            pass
