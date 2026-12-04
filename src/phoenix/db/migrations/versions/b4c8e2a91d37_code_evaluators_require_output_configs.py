"""code evaluators require output configs

Revision ID: b4c8e2a91d37
Revises: e724eb2ee5cf
Create Date: 2026-12-03 00:00:00.000000

A run records its results under the evaluator's output configs, so a code evaluator
needs at least one. Evaluators saved with an empty list get a single free-form config
named after the evaluator, which accepts any result the code returns.

The downgrade does nothing. An empty list restored on rows that now hold one config
could not be told apart from a config a user wrote, so no row is changed back.
"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b4c8e2a91d37"
down_revision: Union[str, None] = "e724eb2ee5cf"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _is_empty_json_array(column: str) -> str:
    if op.get_bind().dialect.name == "postgresql":
        # JSONB equality, because PostgreSQL may evaluate jsonb_array_length, which
        # rejects non-arrays, before a jsonb_typeof guard in the same conjunction.
        return f"{column} = '[]'::jsonb"
    return f"json_type({column}) = 'array' AND json_array_length({column}) = 0"


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        freeform_config = "jsonb_build_array(jsonb_build_object('type', 'FREEFORM', 'name', name))"
    else:
        freeform_config = "json_array(json_object('type', 'FREEFORM', 'name', name))"
    op.execute(
        "UPDATE code_evaluators SET output_configs = "
        f"(SELECT {freeform_config} FROM evaluators WHERE evaluators.id = code_evaluators.id) "
        f"WHERE {_is_empty_json_array('output_configs')}"
    )


def downgrade() -> None:
    pass
