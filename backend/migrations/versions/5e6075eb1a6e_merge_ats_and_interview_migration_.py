"""merge ats and interview migration branches

Revision ID: 5e6075eb1a6e
Revises: e723624cfc03, f4a6c9d21b70
Create Date: 2026-12-10 15:34:10.860884

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5e6075eb1a6e'
down_revision: Union[str, Sequence[str], None] = ('e723624cfc03', 'f4a6c9d21b70')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
