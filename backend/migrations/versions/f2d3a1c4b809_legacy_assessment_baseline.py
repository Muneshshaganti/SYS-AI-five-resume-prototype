"""Historical baseline for the assessment schema already present in deployed databases.

Revision ID: f2d3a1c4b809
Revises: c41c2d950f3a

The original revision was created and applied before the migration branch was reset.
This replacement is intentionally a no-op: existing databases at this revision keep
their already-created assessment tables, while fresh databases traverse the same
revision graph and create the current schema in d710ac2b93f1.
"""
from typing import Sequence, Union

from alembic import op


revision: str = "f2d3a1c4b809"
down_revision: Union[str, Sequence[str], None] = "c41c2d950f3a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Historical schema is already represented by the following reconciliation.
    pass


def downgrade() -> None:
    raise RuntimeError("Historical assessment baseline is forward-only; restore from a database backup.")
