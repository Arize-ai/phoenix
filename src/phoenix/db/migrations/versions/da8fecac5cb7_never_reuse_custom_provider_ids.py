"""never reuse custom provider ids

Revision ID: da8fecac5cb7
Revises: e724eb2ee5cf
Create Date: 2026-12-04 14:51:28.106343

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "da8fecac5cb7"
down_revision: Union[str, None] = "e724eb2ee5cf"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLE = "generative_model_custom_providers"


def _recreate_table(*, autoincrement: bool) -> None:
    # Credential tokens are bound to a provider's id, so an id handed to a new provider
    # would let the old provider's tokens decrypt for it. SQLite reuses the id of a deleted
    # newest row unless the table declares AUTOINCREMENT; PostgreSQL sequences never do.
    if op.get_bind().dialect.name != "sqlite":
        return
    with op.batch_alter_table(
        _TABLE,
        recreate="always",
        table_kwargs={"sqlite_autoincrement": autoincrement},
    ):
        pass


def upgrade() -> None:
    _recreate_table(autoincrement=True)


def downgrade() -> None:
    _recreate_table(autoincrement=False)
