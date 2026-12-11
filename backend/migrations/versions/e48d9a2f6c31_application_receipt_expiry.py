"""Add expiry to candidate application receipt capabilities.

Revision ID: e48d9a2f6c31
Revises: d710ac2b93f1
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e48d9a2f6c31"
down_revision: Union[str, Sequence[str], None] = "d710ac2b93f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("applications"):
        columns = {item["name"] for item in inspector.get_columns("applications")}
        if "receipt_token_expires_at" not in columns:
            op.add_column(
                "applications",
                sa.Column("receipt_token_expires_at", sa.DateTime(), nullable=True),
            )


def downgrade() -> None:
    raise RuntimeError("Receipt capability migration is forward-only; retain receipt history.")
