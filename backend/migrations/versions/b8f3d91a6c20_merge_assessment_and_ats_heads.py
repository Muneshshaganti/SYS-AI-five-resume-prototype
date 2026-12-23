"""Merge the assessment test-case and ATS/interview migration heads.

Revision ID: b8f3d91a6c20
Revises: 5e6075eb1a6e, 94afc67907f0
Create Date: 2026-12-23
"""

from typing import Sequence, Union

from alembic import op


revision: str = "b8f3d91a6c20"
down_revision: Union[str, Sequence[str], None] = (
    "5e6075eb1a6e",
    "94afc67907f0",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Join the existing migration branches; no schema operation is needed."""
    pass


def downgrade() -> None:
    """No schema operation is needed to undo this merge revision."""
    pass
