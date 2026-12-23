
"""add test cases to assessment questions

Revision ID: 94afc67907f0
Revises: f3a9c6d12e80
Create Date: 2026-12-22 10:47:00.445425

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '94afc67907f0'
down_revision: Union[str, Sequence[str], None] = 'f3a9c6d12e80'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'assessment_questions',
        sa.Column(
            'test_cases',
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'")
        )
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('assessment_questions', 'test_cases')
