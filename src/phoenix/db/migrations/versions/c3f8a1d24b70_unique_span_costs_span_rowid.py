"""enforce one span_costs row per span

Revision ID: c3f8a1d24b70
Revises: 5d472ea4b4be
Create Date: 2026-09-03 00:00:00.000000

Makes ix_span_costs_span_rowid unique, since Span.span_cost is a scalar
relationship. Existing duplicates are collapsed first, keeping the highest id
for each span. Their span_cost_details rows are deleted explicitly because
SQLite does not enforce ON DELETE CASCADE on the migration connection.

CONCURRENTLY support (opt-in via PHOENIX_MIGRATE_INDEX_CONCURRENTLY=true)
follows 4aad9107d196. The dedupe runs and commits first; if a duplicate is
written before the unique build finishes, the build fails and leaves an
INVALID index, which the validity check reports.
"""

import os
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3f8a1d24b70"
down_revision: Union[str, None] = "5d472ea4b4be"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_INDEX_NAME = "ix_span_costs_span_rowid"

_SUPERSEDED_SPAN_COST = """
    EXISTS (
        SELECT 1 FROM span_costs AS newer
        WHERE newer.span_rowid = span_costs.span_rowid
        AND newer.id > span_costs.id
    )
"""


def _use_concurrently() -> bool:
    """CONCURRENTLY is opt-in (PostgreSQL only) via PHOENIX_MIGRATE_INDEX_CONCURRENTLY."""
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return False
    return os.environ.get("PHOENIX_MIGRATE_INDEX_CONCURRENTLY", "").lower() == "true"


def _enable_autocommit() -> None:
    """Exit the current transaction and enable autocommit at the DBAPI level."""
    dbapi_conn = op.get_bind().connection.dbapi_connection
    assert dbapi_conn is not None
    dbapi_conn.commit()
    dbapi_conn.autocommit = True


def _disable_autocommit() -> None:
    """Restore transactional mode at the DBAPI level."""
    dbapi_conn = op.get_bind().connection.dbapi_connection
    assert dbapi_conn is not None
    dbapi_conn.autocommit = False


def _assert_index_is_valid(index_name: str) -> None:
    """Fail loudly if the named index exists but is INVALID (PostgreSQL only)."""
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    is_valid = connection.execute(
        sa.text("SELECT indisvalid FROM pg_index WHERE indexrelid = to_regclass(:name)"),
        {"name": index_name},
    ).scalar()
    if is_valid is False:
        raise RuntimeError(
            f"Index {index_name} exists but is INVALID: a previous CONCURRENTLY build "
            "failed, or another replica is still building it. If no build is in "
            f"progress, run DROP INDEX CONCURRENTLY IF EXISTS {index_name} and rerun "
            "the migration."
        )


def _swap_index(*, unique: bool) -> None:
    concurrently = _use_concurrently()
    if concurrently:
        _enable_autocommit()
    try:
        op.drop_index(
            _INDEX_NAME,
            table_name="span_costs",
            if_exists=True,
            postgresql_concurrently=concurrently,
        )
        op.create_index(
            _INDEX_NAME,
            "span_costs",
            ["span_rowid"],
            unique=unique,
            if_not_exists=True,
            postgresql_concurrently=concurrently,
        )
        _assert_index_is_valid(_INDEX_NAME)
    finally:
        if concurrently:
            _disable_autocommit()


def upgrade() -> None:
    op.execute(
        f"""
        DELETE FROM span_cost_details
        WHERE span_cost_id IN (
            SELECT id FROM span_costs WHERE {_SUPERSEDED_SPAN_COST}
        )
        """
    )
    op.execute(f"DELETE FROM span_costs WHERE {_SUPERSEDED_SPAN_COST}")
    _swap_index(unique=True)


def downgrade() -> None:
    _swap_index(unique=False)
