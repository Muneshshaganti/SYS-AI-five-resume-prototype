"""merge job and candidate application migration branches

Revision ID: 38cf1dac274f
Revises: 2f4b9a1c7d30, a1d802dcc8eb
Create Date: 2026-12-02 11:51:45.687987

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '38cf1dac274f'
down_revision: Union[str, Sequence[str], None] = ('2f4b9a1c7d30', 'a1d802dcc8eb')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
