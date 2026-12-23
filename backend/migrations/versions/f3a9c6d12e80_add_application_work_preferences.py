"""Store candidate work preferences for location suitability scoring.

Revision ID: f3a9c6d12e80
Revises: c7d4e8f1a290
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f3a9c6d12e80"
down_revision: Union[str, Sequence[str], None] = "c7d4e8f1a290"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "applications",
        sa.Column("work_preferences", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("applications", "work_preferences")
